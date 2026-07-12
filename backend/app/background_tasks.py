"""
Background Tasks - Frame processing, performance monitoring, and event publishing
"""
import asyncio
import time
import logging
import base64
from typing import Dict, List, Optional
from datetime import datetime

import cv2

from config.settings import Settings
from app.detection_engine import DetectionEngine
from app.video_stream_manager import VideoStreamManager
from services.websocket_manager import WebSocketManager
from app.storage_service import StorageService
from models.pydantic import DetectionEvent, PerformanceMetrics

logger = logging.getLogger(__name__)


class ProcessingPipeline:
    """Background task for processing frames from all cameras with monitoring."""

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
        
        # Metrics storage
        self.metrics: Dict[str, PerformanceMetrics] = {}
        # Internal counters for calculating FPS
        self._frame_counts: Dict[str, int] = {}
        self._fps_timers: Dict[str, float] = {}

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

            start_time = time.time()

            try:
                # Initialize metrics tracking for new camera
                if camera_id not in self.metrics:
                    self.metrics[camera_id] = PerformanceMetrics(camera_id=camera_id)
                    self._frame_counts[camera_id] = 0
                    self._fps_timers[camera_id] = time.time()

                # Run inference
                detections = await self.detection_engine.process_frame(frame)

                # Process each detection event
                for event in detections:
                    event.camera_id = camera_id
                    # Store in database
                    self.storage.persist_detection(event)
                    # Broadcast to WebSocket clients
                    await self.ws_manager.broadcast({
                        "type": "detection",
                        "data": event.model_dump(mode="json")
                    })

                # Performance metric calculation
                elapsed_ms = (time.time() - start_time) * 1000.0
                if elapsed_ms > 500.0:
                    logger.warning(f"Performance Warning: Frame processing time for {camera_id} exceeded 500ms ({elapsed_ms:.1f}ms)")

                # Update processing time average
                metric = self.metrics[camera_id]
                metric.avg_processing_time_ms = (metric.avg_processing_time_ms * 0.95) + (elapsed_ms * 0.05)
                metric.last_frame_time = datetime.now()

                # Update frame count for FPS calculation
                self._frame_counts[camera_id] += 1
                now = time.time()
                fps_elapsed = now - self._fps_timers[camera_id]
                if fps_elapsed >= 2.0:  # Calculate every 2 seconds
                    metric.frame_rate = self._frame_counts[camera_id] / fps_elapsed
                    self._frame_counts[camera_id] = 0
                    self._fps_timers[camera_id] = now

                # Encode frame to base64 jpeg
                _, buffer = cv2.imencode('.jpg', frame)
                frame_base64 = base64.b64encode(buffer).decode('utf-8')
                frame_data = f"data:image/jpeg;base64,{frame_base64}"

                # Broadcast frame with its detection overlays
                await self.ws_manager.broadcast({
                    "type": "frame",
                    "data": {
                        "camera_id": camera_id,
                        "frame": frame_data,
                        "detections": [event.model_dump(mode="json") for event in detections]
                    }
                })

            except Exception as e:
                logger.error(f"Error processing frame from {camera_id}: {e}")

    def get_metrics(self) -> List[PerformanceMetrics]:
        """Retrieve latest performance metrics for all cameras."""
        return list(self.metrics.values())
