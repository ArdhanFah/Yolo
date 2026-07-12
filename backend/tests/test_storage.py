import pytest
from unittest.mock import MagicMock
from datetime import datetime
from config.settings import Settings
from models.pydantic import DetectionEvent, BoundingBox, Detection
from app.storage_service import StorageService, DetectionRepository


def test_storage_service_retry_logic():
    """Unit test for StorageService retry logic with exponential backoff."""
    settings = Settings()
    settings.storage.database_url = "sqlite:///:memory:"
    settings.storage.retry_attempts = 3
    settings.storage.retry_delay_ms = 10  # Low delay for fast test

    storage_service = StorageService(settings)
    
    # Mock repository save_detection to fail
    storage_service.repository.save_detection = MagicMock(return_value=None)

    bbox = BoundingBox(x1=10, y1=10, x2=20, y2=20)
    det = Detection(bbox=bbox, confidence=0.95, class_name="person", model_name="yolo-person")
    event = DetectionEvent(camera_id="cam_1", model_name="yolo-person", detection=det)

    # Persist should return False after max retries
    result = storage_service.persist_detection(event)
    assert result is False
    assert storage_service.repository.save_detection.call_count == 3
    
    # Event should be in retry queue
    assert event in storage_service.retry_queue


def test_storage_service_process_retry_queue():
    """Unit test verifying retry queue processing."""
    settings = Settings()
    settings.storage.database_url = "sqlite:///:memory:"
    storage_service = StorageService(settings)

    # Create dummy event
    bbox = BoundingBox(x1=10, y1=10, x2=20, y2=20)
    det = Detection(bbox=bbox, confidence=0.95, class_name="person", model_name="yolo-person")
    event = DetectionEvent(camera_id="cam_1", model_name="yolo-person", detection=det)

    storage_service.retry_queue.append(event)
    
    # Mock success on next attempt
    storage_service.repository.save_detection = MagicMock(return_value="det_123")

    processed = storage_service.process_retry_queue()
    assert processed == 1
    assert len(storage_service.retry_queue) == 0
