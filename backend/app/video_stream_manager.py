"""
Video Stream Manager - Manages multiple camera sources
"""
import cv2
import queue
import threading
import time
import logging
from typing import Dict, Optional, Callable
from datetime import datetime

from config.settings import CameraConfig

logger = logging.getLogger(__name__)


class CameraSource:
    """Manages a single camera source with reconnection logic."""

    def __init__(self, config: CameraConfig, on_status_change: Optional[Callable[[str, str, str], None]] = None):
        self.config = config
        self.camera_id = config.camera_id
        self.source_url = config.source_url
        self.source_type = config.source_type
        self.frame_rate = config.frame_rate
        self.width = config.width
        self.height = config.height
        self.on_status_change = on_status_change
        self.status = "offline"

        self.cap: Optional[cv2.VideoCapture] = None
        self.frame_queue = queue.Queue(maxsize=30)
        self.thread: Optional[threading.Thread] = None
        self.running = False
        self.last_frame: Optional[cv2.typing.MatLike] = None

    def start(self) -> bool:
        """Start the camera capture thread."""
        # Validate connection URL
        url = self.source_url
        if url.isdigit():
            url = int(url)

        try:
            self.cap = cv2.VideoCapture(url)
            if not self.cap.isOpened():
                logger.error(f"Failed to open camera: {self.camera_id}")
                self._update_status("error", f"Failed to open camera: {self.camera_id}")
                return False

            # Set resolution
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
            self.cap.set(cv2.CAP_PROP_FPS, self.frame_rate)

            self.running = True
            self._update_status("online", "Camera started successfully")
            self.thread = threading.Thread(target=self._capture_loop, daemon=True)
            self.thread.start()

            return True
        except Exception as e:
            logger.exception(f"Error starting camera {self.camera_id}: {e}")
            self._update_status("error", f"Error starting camera: {e}")
            return False

    def _update_status(self, status: str, message: str = ""):
        self.status = status
        if self.on_status_change:
            try:
                self.on_status_change(self.camera_id, status, message)
            except Exception as e:
                logger.error(f"Error executing on_status_change callback: {e}")

    def _capture_loop(self) -> None:
        """Background thread for capturing frames with reconnection."""
        retry_count = 0
        max_retries = 30
        retry_interval = 10.0

        while self.running:
            if self.cap is None or not self.cap.isOpened():
                # Reconnection attempt
                retry_count += 1
                self._update_status("offline", f"Attempting to reconnect ({retry_count}/{max_retries})...")
                
                url = self.source_url
                if url.isdigit():
                    url = int(url)
                
                try:
                    self.cap = cv2.VideoCapture(url)
                    if self.cap.isOpened():
                        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
                        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
                        self.cap.set(cv2.CAP_PROP_FPS, self.frame_rate)
                        retry_count = 0
                        self._update_status("online", "Camera reconnected successfully")
                    else:
                        raise Exception("Capture source failed to open")
                except Exception as e:
                    logger.error(f"Reconnection attempt {retry_count} failed for camera {self.camera_id}: {e}")
                    if retry_count >= max_retries:
                        self._update_status("error", f"Reconnection failed after {max_retries} attempts.")
                        break
                    time.sleep(retry_interval)
                    continue

            ret, frame = self.cap.read()

            if not ret:
                logger.warning(f"Failed to read frame from camera: {self.camera_id}")
                if self.cap:
                    self.cap.release()
                    self.cap = None
                continue

            # Put frame in queue (non-blocking)
            try:
                self.frame_queue.put_nowait(frame)
                self.last_frame = frame.copy()
            except queue.Full:
                # Drop oldest frame if queue is full
                try:
                    self.frame_queue.get_nowait()
                    self.frame_queue.put_nowait(frame)
                    self.last_frame = frame.copy()
                except queue.Empty:
                    pass
            
            # Sleep briefly to yield thread control, letting cv2.VideoCapture control the rate
            time.sleep(0.001)

    def get_frame(self) -> Optional[cv2.typing.MatLike]:
        """Get the latest frame from the queue (non-blocking)."""
        latest_frame = None
        # Drain queue to discard stale frames and get the absolute latest frame
        while not self.frame_queue.empty():
            try:
                latest_frame = self.frame_queue.get_nowait()
            except queue.Empty:
                break
        
        if latest_frame is not None:
            return latest_frame
        return self.last_frame

    def stop(self) -> None:
        """Stop the camera capture and release resources."""
        self.running = False

        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=2)

        if self.cap:
            self.cap.release()
            self.cap = None

        # Clear the queue
        while not self.frame_queue.empty():
            try:
                self.frame_queue.get_nowait()
            except queue.Empty:
                break
        
        self._update_status("offline", "Camera stopped")


class VideoStreamManager:
    """Manages multiple camera sources."""

    def __init__(self, settings, on_status_change: Optional[Callable[[str, str, str], None]] = None):
        self.settings = settings
        self.on_status_change = on_status_change
        self.cameras: Dict[str, CameraSource] = {}
        self.camera_configs: Dict[str, CameraConfig] = {}

    def add_camera(self, camera_id: str) -> bool:
        """Add and start a camera source."""
        config = self.settings.cameras.get(camera_id)
        if config is None:
            logger.error(f"Camera configuration not found: {camera_id}")
            return False

        if not config.enabled:
            logger.warning(f"Camera is disabled: {camera_id}")
            return False

        if camera_id in self.cameras:
            logger.warning(f"Camera already exists: {camera_id}")
            return False

        camera = CameraSource(config, on_status_change=self.on_status_change)
        if not camera.start():
            logger.error(f"Failed to start camera: {camera_id}")
            return False

        self.cameras[camera_id] = camera
        self.camera_configs[camera_id] = config

        logger.info(f"Camera added: {camera_id}")
        return True

    def remove_camera(self, camera_id: str) -> bool:
        """Remove and stop a camera source."""
        if camera_id not in self.cameras:
            return False

        camera = self.cameras[camera_id]
        camera.stop()

        del self.cameras[camera_id]
        del self.camera_configs[camera_id]

        logger.info(f"Camera removed: {camera_id}")
        return True

    def get_all_frames(self) -> Dict[str, Optional[cv2.typing.MatLike]]:
        """Get latest frames from all active cameras."""
        frames = {}
        for camera_id, camera in self.cameras.items():
            frames[camera_id] = camera.get_frame()
        return frames

    def get_camera_status(self, camera_id: str) -> str:
        """Get the status of a camera."""
        if camera_id not in self.cameras:
            return "not_found"
        return self.cameras[camera_id].status

    def stop_all(self) -> None:
        """Stop all camera sources."""
        for camera_id, camera in list(self.cameras.items()):
            camera.stop()
        self.cameras.clear()
        self.camera_configs.clear()
