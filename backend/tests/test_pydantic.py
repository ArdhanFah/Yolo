import pytest
from hypothesis import given, strategies as st
from datetime import datetime
from models.pydantic import BoundingBox, Detection, DetectionEvent
from pydantic import ValidationError


# Strategies
st_float = st.floats(allow_nan=False, allow_infinity=False)
st_confidence = st.floats(min_value=0.0, max_value=1.0)


@given(
    x1=st.floats(min_value=0.0, max_value=1000.0),
    y1=st.floats(min_value=0.0, max_value=1000.0),
    x2=st.floats(min_value=0.0, max_value=1000.0),
    y2=st.floats(min_value=0.0, max_value=1000.0)
)
def test_property_bbox_validation(x1, y1, x2, y2):
    """Property 3: Bounding Box Coordinates Validation."""
    if x1 >= x2 or y1 >= y2:
        with pytest.raises(ValidationError):
            BoundingBox(x1=x1, y1=y1, x2=x2, y2=y2)
    else:
        bbox = BoundingBox(x1=x1, y1=y1, x2=x2, y2=y2)
        assert bbox.x1 == x1
        assert bbox.y1 == y1
        assert bbox.x2 == x2
        assert bbox.y2 == y2


@given(
    camera_id=st.text(min_size=1),
    model_name=st.text(min_size=1),
    x1=st.floats(min_value=0.0, max_value=100.0),
    y1=st.floats(min_value=0.0, max_value=100.0),
    width=st.floats(min_value=1.0, max_value=100.0),
    height=st.floats(min_value=1.0, max_value=100.0),
    confidence=st_confidence,
    class_name=st.text(min_size=1)
)
def test_property_detection_serialization_roundtrip(
    camera_id, model_name, x1, y1, width, height, confidence, class_name
):
    """Property 5: Detection Event Serialization Round-Trip."""
    bbox = BoundingBox(x1=x1, y1=y1, x2=x1 + width, y2=y1 + height)
    det = Detection(
        bbox=bbox,
        confidence=confidence,
        class_name=class_name,
        model_name=model_name
    )
    event = DetectionEvent(
        camera_id=camera_id,
        model_name=model_name,
        detection=det,
        timestamp=datetime.now()
    )

    # Dump
    dumped = event.model_dump()
    # Load back
    loaded = DetectionEvent(**dumped)

    assert loaded.id == event.id
    assert loaded.camera_id == event.camera_id
    assert loaded.model_name == event.model_name
    assert loaded.detection.bbox.x1 == event.detection.bbox.x1
    assert loaded.detection.confidence == event.detection.confidence
    assert loaded.detection.class_name == event.detection.class_name


@given(
    model_name=st.text(min_size=1)
)
def test_property_fire_detection_priority(model_name):
    """Property 4: Fire Detection Priority Assignment."""
    bbox = BoundingBox(x1=0, y1=0, x2=10, y2=10)
    det = Detection(
        bbox=bbox,
        confidence=0.8,
        class_name="fire" if "fire" in model_name.lower() else "person",
        model_name=model_name
    )
    
    # Priority defaults to normal but set_priority validator overrides it
    event = DetectionEvent(
        camera_id="cam_1",
        model_name=model_name,
        detection=det,
        priority="normal"
    )

    if "fire" in model_name.lower():
        assert event.priority == "high"
    else:
        assert event.priority == "normal"
