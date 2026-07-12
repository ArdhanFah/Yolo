import pytest
from unittest.mock import AsyncMock, MagicMock
from config.settings import Settings
from models.pydantic import BoundingBox, Detection, DetectionEvent
from app.detection_engine import DetectionEngine, DetectionModel, YOLOPersonDetector


@pytest.mark.asyncio
async def test_confidence_threshold_filtering():
    """Property 2: Confidence Threshold Event Creation."""
    # Create detector with threshold 0.5
    detector = YOLOPersonDetector(confidence_threshold=0.5)
    detector.is_loaded = True
    detector.use_fallback = False

    # Mock raw model inference results
    raw_box_low = MagicMock()
    raw_box_low.conf = [0.3]
    raw_box_low.cls = [0]
    raw_box_low.xyxy = [[10, 10, 50, 50]]

    raw_box_high = MagicMock()
    raw_box_high.conf = [0.8]
    raw_box_high.cls = [0]
    raw_box_high.xyxy = [[10, 10, 50, 50]]
    
    def mock_model_call(frame, conf=0.5, verbose=False):
        boxes = [raw_box_high] if conf > 0.3 else [raw_box_low, raw_box_high]
        return [MagicMock(boxes=boxes, names={0: "person"})]

    detector.model = MagicMock(side_effect=mock_model_call)

    detections = await detector.process(None)
    # Only the high-confidence box should pass (conf=0.8)
    assert len(detections) == 1
    assert detections[0].confidence == 0.8


@pytest.mark.asyncio
async def test_model_execution_filtering():
    """Property 8: Model Execution Filtering."""
    settings = Settings()
    engine = DetectionEngine(settings)

    model_a = AsyncMock(spec=DetectionModel)
    model_a.get_model_name.return_value = "model-a"
    model_b = AsyncMock(spec=DetectionModel)
    model_b.get_model_name.return_value = "model-b"

    engine.register_model("a", model_a)
    engine.register_model("b", model_b)

    # Enable model_a only
    engine.enable_model("a")

    await engine.process_frame(None)
    
    model_a.process.assert_called_once()
    model_b.process.assert_not_called()


@pytest.mark.asyncio
async def test_model_failure_isolation():
    """Unit tests for model failure isolation (Task 4.8)."""
    settings = Settings()
    engine = DetectionEngine(settings)

    model_fail = AsyncMock(spec=DetectionModel)
    model_fail.get_model_name.return_value = "yolo-fail"
    model_fail.process.side_effect = Exception("GPU out of memory")

    model_ok = AsyncMock(spec=DetectionModel)
    model_ok.get_model_name.return_value = "yolo-ok"
    bbox = BoundingBox(x1=0, y1=0, x2=10, y2=10)
    model_ok.process.return_value = [
        Detection(bbox=bbox, confidence=0.9, class_name="person", model_name="yolo-ok")
    ]

    engine.register_model("fail", model_fail)
    engine.register_model("ok", model_ok)

    engine.enable_model("fail")
    engine.enable_model("ok")

    # Even though one model throws, the other should execute successfully
    events = await engine.process_frame(None)
    
    assert len(events) == 1
    assert events[0].model_name == "yolo-ok"
