"""
Background Tasks - Frame processing and event publishing
"""
import asyncio
import time
import logging
from typing import Dict
from datetime import datetime

import cv2

from config.settings import Settings
from app.detection_engine import DetectionEngine
from app.video_stream_manager import VideoStreamManager
from services.websocket_manager import WebSocketManager
from app.storage_service import StorageService
from models.pydantic import DetectionEvent

logger = logging.getLogger(__name__)


class ProcessingPipeline:
    """Background task for processing frames from all cameras."""

    def __init__(
        self,
        settings: Settings,
        detection_engine: DetectionEngine,
        video_manager: VideoStreamManager,
        ws_manager: WebSocketManager,
        storage: StorageService
    ):
        self.settings = settings
        self.detection_engine = detection_engine
        self.video_manager = video_manager
        self.ws_manager = ws_manager
        self.storage = storage
        self.running = False
        self.processing_interval = 1.0 / settings.processing.frame_processing_rate

    async def start(self) -> None:
        """Start the background processing loop."""
        self.running = True
        logger.info("Starting background processing loop")

        while self.running:
            start_time = time.time()

            try:
                await self._process_all_cameras()
            except Exception as e:
                logger.error(f"Error in processing loop: {e}")

            # Maintain consistent frame rate
            elapsed = time.time() - start_time
            sleep_time = self.processing_interval - elapsed
            if sleep_time > 0:
                await asyncio.sleep(sleep_time)

    async def stop(self) -> None:
        """Stop the background processing loop."""
        self.running = False
        logger.info("Stopping background processing loop")

    async def _process_all_cameras(self) -> None:
        """Process frames from all active cameras."""
        frames = self.video_manager.get_all_frames()

        for camera_id, frame in frames.items():
            if frame is None:
                continue

            try:
                # Run inference
                detections = await self.detection_engine.process_frame(frame)

                # Process each detection
                for detection in detections:
                    detection.camera_id = camera_id

                    # Publish to WebSocket
                    await self.ws_manager.broadcast({
                        "type": "detection",
                        "data": detection.model_dump()
                    })

                    # Store in database
                    self.storage.persist_detection(detection)

            except Exception as e:
                logger.error(f"Error processing frame from {camera_id}: {e}")

    def _publish_detection(self, event: DetectionEvent) -> None:
        """Publish a detection event to WebSocket clients."""
        self.ws_manager.broadcast({
            "type": "detection",
            "data": event.model_dump()
        }).result()

    def _store_detection(self, event: DetectionEvent) -> None:
        """Store a detection event in the database."""
        self.storage.persist_detection(event)
