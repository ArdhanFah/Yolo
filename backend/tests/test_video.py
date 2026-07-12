import pytest
from unittest.mock import MagicMock, patch
from config.settings import Settings, CameraConfig
from app.video_stream_manager import CameraSource, VideoStreamManager


def test_camera_source_start_failure():
    """Unit test for CameraSource handling connection failures."""
    config = CameraConfig(
        camera_id="cam_fail",
        source_url="invalid_url_string_123",
        source_type="rtsp",
        enabled=True
    )
    
    # Mock cv2.VideoCapture to return un-opened stream
    with patch("cv2.VideoCapture") as mock_capture:
        mock_cap_instance = MagicMock()
        mock_cap_instance.isOpened.return_value = False
        mock_capture.return_value = mock_cap_instance

        status_changes = []
        def callback(camera_id, status, msg):
            status_changes.append(status)

        cam = CameraSource(config, on_status_change=callback)
        success = cam.start()
        
        assert success is False
        assert cam.status == "error"
        assert "error" in status_changes


def test_video_stream_manager_add_remove():
    """Unit test for VideoStreamManager adding/removing cameras."""
    settings = Settings()
    settings.cameras["cam_test"] = CameraConfig(
        camera_id="cam_test",
        source_url="0",
        source_type="webcam",
        enabled=True
    )
    
    manager = VideoStreamManager(settings)

    with patch("cv2.VideoCapture") as mock_capture:
        mock_cap_instance = MagicMock()
        mock_cap_instance.isOpened.return_value = True
        mock_cap_instance.read.return_value = (True, MagicMock())
        mock_capture.return_value = mock_cap_instance

        success = manager.add_camera("cam_test")
        assert success is True
        assert "cam_test" in manager.cameras
        assert manager.get_camera_status("cam_test") == "online"

        manager.remove_camera("cam_test")
        assert "cam_test" not in manager.cameras
        assert manager.get_camera_status("cam_test") == "not_found"
