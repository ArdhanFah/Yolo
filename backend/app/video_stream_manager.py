"""
Video Stream Manager - Manages multiple camera sources
"""
import cv2
import queue
import threading
from typing import Dict, Optional
from datetime import datetime

from config.settings import CameraConfig


class CameraSource:
    """Manages a single camera source."""

    def __init__(self, config: CameraConfig):
        self.config = config
        self.camera_id = config.camera_id
        self.source_url = config.source_url
        self.source_type = config.source_type
        self.frame_rate = config.frame_rate
        self.width = config.width
        self.height = config.height

        self.cap: Optional[cv2.VideoCapture] = None
        self.frame_queue = queue.Queue(maxsize=30)
        self.thread: Optional[threading.Thread] = None
        self.running = False
        self.last_frame: Optional[cv2.typing.MatLike] = None

    def start(self) -> bool:
        """Start the camera capture thread."""
        try:
            # Initialize video capture
            self.cap = cv2.VideoCapture(self.source_url)

            if not self.cap.isOpened():
                print(f"Failed to open camera: {self.camera_id}")
                return False

            # Set resolution
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
            self.cap.set(cv2.CAP_PROP_FPS, self.frame_rate)

            self.running = True
            self.thread = threading.Thread(target=self._capture_loop, daemon=True)
            self.thread.start()

            return True
        except Exception as e:
            print(f"Error starting camera {self.camera_id}: {e}")
            return False

    def _capture_loop(self) -> None:
        """Background thread for capturing frames."""
        while self.running and self.cap.isOpened():
            ret, frame = self.cap.read()

            if not ret:
                print(f"Failed to read frame from camera: {self.camera_id}")
                break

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

    def get_frame(self) -> Optional[cv2.typing.MatLike]:
        """Get the latest frame from the queue (non-blocking)."""
        try:
            return self.frame_queue.get_nowait()
        except queue.Empty:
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


class VideoStreamManager:
    """Manages multiple camera sources."""

    def __init__(self, settings):
        self.settings = settings
        self.cameras: Dict[str, CameraSource] = {}
        self.camera_configs: Dict[str, CameraConfig] = {}

    def add_camera(self, camera_id: str) -> bool:
        """Add and start a camera source."""
        config = self.settings.cameras.get(camera_id)
        if config is None:
            print(f"Camera configuration not found: {camera_id}")
            return False

        if not config.enabled:
            print(f"Camera is disabled: {camera_id}")
            return False

        if camera_id in self.cameras:
            print(f"Camera already exists: {camera_id}")
            return False

        camera = CameraSource(config)
        if not camera.start():
            print(f"Failed to start camera: {camera_id}")
            return False

        self.cameras[camera_id] = camera
        self.camera_configs[camera_id] = config

        print(f"Camera added: {camera_id}")
        return True

    def remove_camera(self, camera_id: str) -> bool:
        """Remove and stop a camera source."""
        if camera_id not in self.cameras:
            return False

        camera = self.cameras[camera_id]
        camera.stop()

        del self.cameras[camera_id]
        del self.camera_configs[camera_id]

        print(f"Camera removed: {camera_id}")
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

        camera = self.cameras[camera_id]
        if camera.cap and camera.cap.isOpened():
            return "online"
        return "offline"

    def stop_all(self) -> None:
        """Stop all camera sources."""
        for camera_id, camera in list(self.cameras.items()):
            camera.stop()
        self.cameras.clear()
        self.camera_configs.clear()
