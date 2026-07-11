"""
Storage Service - Handles database operations
"""
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
from sqlalchemy import create_engine, asc, desc
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.exc import SQLAlchemyError
import time

from models.database import Base, DetectionEventModel, CameraSourceModel, SystemConfigModel
from models.pydantic import DetectionEvent, CameraStatus
from config.settings import Settings


class DetectionRepository:
    """Repository for database operations on detection events."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.engine = create_engine(
            settings.storage.database_url,
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=10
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

    def persist_detection(self, event: DetectionEvent) -> bool:
        """Persist a detection event with retry logic."""
        attempts = 0
        while attempts < self.max_retries:
            try:
                result = self.repository.save_detection(event)
                if result:
                    return True
                return False
            except Exception as e:
                print(f"Storage attempt {attempts + 1} failed: {e}")
                attempts += 1
                if attempts < self.max_retries:
                    time.sleep(self.retry_delay_ms / 1000.0)

        # Add to retry queue if all attempts failed
        self.retry_queue.append(event)
        print(f"Event added to retry queue: {event.id}")
        return False

    def process_retry_queue(self) -> int:
        """Process events in the retry queue."""
        processed = 0
        failed = []

        for event in self.retry_queue:
            if self.persist_detection(event):
                processed += 1
            else:
                failed.append(event)

        self.retry_queue = failed
        return processed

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
