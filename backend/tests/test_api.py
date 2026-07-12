import pytest
from fastapi.testclient import TestClient
from app.main import app, settings
from config.settings import CameraConfig

client = TestClient(app)


def test_api_health():
    """Integration test for health endpoint."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"


def test_api_get_config():
    """Integration test for config endpoint."""
    response = client.get("/api/config")
    assert response.status_code == 200
    data = response.json()
    assert "websocket" in data


def test_api_cameras_crud():
    """Integration test for adding and removing cameras."""
    # Add camera
    new_cam = {
        "camera_id": "test_api_cam",
        "source_url": "0",
        "source_type": "webcam",
        "enabled": False  # Keep disabled so it doesn't spin up threads during test
    }
    response = client.post("/api/cameras", json=new_cam)
    assert response.status_code == 200
    
    # List cameras and verify addition
    response = client.get("/api/cameras")
    assert response.status_code == 200
    cameras_list = response.json()
    assert any(c["camera_id"] == "test_api_cam" for c in cameras_list)

    # Delete camera
    response = client.delete("/api/cameras/test_api_cam")
    assert response.status_code == 200

    # List again and verify deletion
    response = client.get("/api/cameras")
    assert response.status_code == 200
    cameras_list = response.json()
    assert not any(c["camera_id"] == "test_api_cam" for c in cameras_list)
