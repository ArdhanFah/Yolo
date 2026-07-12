"""
Storage Service - Handles database operations
"""
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
from sqlalchemy import create_engine, asc, desc
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.exc import SQLAlchemyError
import time
import logging
import threading

logger = logging.getLogger(__name__)

from models.database import Base, DetectionEventModel, CameraSourceModel, SystemConfigModel
from models.pydantic import DetectionEvent, CameraStatus
from config.settings import Settings


class DetectionRepository:
    """Repository for database operations on detection events."""

    def __init__(self, settings: Settings):
        self.settings = settings
        engine_kwargs = {"pool_pre_ping": True}
        if not settings.storage.database_url.startswith("sqlite"):
            engine_kwargs["pool_size"] = 5
            engine_kwargs["max_overflow"] = 10
            
        self.engine = create_engine(
            settings.storage.database_url,
            **engine_kwargs
        )
        self.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
        self._init_db()

    def _init_db(self) -> None:
        """Initialize database tables."""
        Base.metadata.create_all(bind=self.engine)

    def get_session(self) -> Session:
        """Get a database session."""
        return self.SessionLocal()

    def save_detection(self, event: DetectionEvent) -> Optional[str]:
        """Save a detection event to the database."""
        session = self.SessionLocal()
        try:
            db_event = DetectionEventModel(
                camera_id=event.camera_id,
                model_name=event.model_name,
                bbox_x1=event.detection.bbox.x1,
                bbox_y1=event.detection.bbox.y1,
                bbox_x2=event.detection.bbox.x2,
                bbox_y2=event.detection.bbox.y2,
                confidence=event.detection.confidence,
                class_name=event.detection.class_name,
                timestamp=event.timestamp,
                priority=event.priority
            )
            session.add(db_event)
            session.commit()
            session.refresh(db_event)
            return str(db_event.id)
        except SQLAlchemyError as e:
            session.rollback()
            print(f"Error saving detection: {e}")
            return None
        finally:
            session.close()

    def query_detections(
        self,
        camera_id: Optional[str] = None,
        model_name: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        limit: int = 50,
        offset: int = 0
    ) -> List[DetectionEvent]:
        """Query detection events with filters."""
        session = self.SessionLocal()
        try:
            query = session.query(DetectionEventModel)

            if camera_id:
                query = query.filter(DetectionEventModel.camera_id == camera_id)
            if model_name:
                query = query.filter(DetectionEventModel.model_name == model_name)
            if start_date:
                query = query.filter(DetectionEventModel.timestamp >= start_date)
            if end_date:
                query = query.filter(DetectionEventModel.timestamp <= end_date)

            # Apply sorting by timestamp descending
            query = query.order_by(desc(DetectionEventModel.timestamp))

            # Apply pagination
            query = query.limit(limit).offset(offset)

            results = query.all()

            return [
                DetectionEvent(
                    id=str(event.id),
                    camera_id=event.camera_id,
                    model_name=event.model_name,
                    detection={
                        "bbox": {
                            "x1": event.bbox_x1,
                            "y1": event.bbox_y1,
                            "x2": event.bbox_x2,
                            "y2": event.bbox_y2
                        },
                        "confidence": event.confidence,
                        "class_name": event.class_name,
                        "model_name": event.model_name
                    },
                    timestamp=event.timestamp,
                    priority=event.priority
                )
                for event in results
            ]
        except SQLAlchemyError as e:
            print(f"Error querying detections: {e}")
            return []
        finally:
            session.close()

    def get_detection_by_id(self, detection_id: str) -> Optional[DetectionEvent]:
        """Get a single detection by ID."""
        session = self.SessionLocal()
        try:
            event = session.query(DetectionEventModel).filter(
                DetectionEventModel.id == detection_id
            ).first()

            if event:
                return DetectionEvent(
                    id=str(event.id),
                    camera_id=event.camera_id,
                    model_name=event.model_name,
                    detection={
                        "bbox": {
                            "x1": event.bbox_x1,
                            "y1": event.bbox_y1,
                            "x2": event.bbox_x2,
                            "y2": event.bbox_y2
                        },
                        "confidence": event.confidence,
                        "class_name": event.class_name,
                        "model_name": event.model_name
                    },
                    timestamp=event.timestamp,
                    priority=event.priority
                )
            return None
        except SQLAlchemyError as e:
            print(f"Error getting detection: {e}")
            return None
        finally:
            session.close()


class StorageService:
    """Service for storing and retrieving detection events with retry logic."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.repository = DetectionRepository(settings)
        self.retry_queue: List[DetectionEvent] = []
        self.max_retries = settings.storage.retry_attempts
        self.retry_delay_ms = settings.storage.retry_delay_ms
        self._running = True
        self._retry_thread = threading.Thread(target=self._retry_loop, daemon=True)
        self._retry_thread.start()

    def persist_detection(self, event: DetectionEvent) -> bool:
        """Persist a detection event with retry logic."""
        attempts = 0
        while attempts < self.max_retries:
            try:
                result = self.repository.save_detection(event)
                if result:
                    return True
                raise ValueError("Repository save_detection returned None")
            except Exception as e:
                attempts += 1
                logger.error(f"Storage attempt {attempts}/{self.max_retries} failed for event {event.id}: {e}")
                if attempts < self.max_retries:
                    # Exponential backoff
                    delay = (self.retry_delay_ms / 1000.0) * (2 ** (attempts - 1))
                    time.sleep(delay)

        # Add to retry queue if all attempts failed
        self.retry_queue.append(event)
        logger.warning(f"Event added to retry queue: {event.id}. Current queue size: {len(self.retry_queue)}")
        return False

    def process_retry_queue(self) -> int:
        """Process events in the retry queue."""
        if not self.retry_queue:
            return 0
        
        logger.info(f"Processing retry queue containing {len(self.retry_queue)} events")
        processed = 0
        failed = []

        # We take a snapshot to avoid modifying while iterating
        current_queue = list(self.retry_queue)
        self.retry_queue = []

        for event in current_queue:
            # For queue retry, we try saving once directly
            try:
                result = self.repository.save_detection(event)
                if result:
                    processed += 1
                else:
                    failed.append(event)
            except Exception as e:
                logger.error(f"Failed to retry saving event {event.id}: {e}")
                failed.append(event)

        # Re-append any failed events to the queue
        self.retry_queue.extend(failed)
        if processed > 0:
            logger.info(f"Successfully processed {processed} events from retry queue. Remaining: {len(self.retry_queue)}")
        return processed

    def _retry_loop(self) -> None:
        """Background thread loop for processing the retry queue."""
        while self._running:
            try:
                self.process_retry_queue()
            except Exception as e:
                logger.error(f"Error in retry background loop: {e}")
            time.sleep(10.0)

    def stop(self) -> None:
        """Stop background threads."""
        self._running = False

    def get_detections(
        self,
        camera_id: Optional[str] = None,
        model_name: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        limit: int = 50,
        offset: int = 0
    ) -> List[DetectionEvent]:
        """Get detection events with filters."""
        return self.repository.query_detections(
            camera_id=camera_id,
            model_name=model_name,
            start_date=start_date,
            end_date=end_date,
            limit=limit,
            offset=offset
        )
