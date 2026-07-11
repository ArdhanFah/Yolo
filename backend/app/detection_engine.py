"""
Detection Engine - Manages YOLO models and performs inference
"""
import asyncio
from typing import List, Dict, Optional
from datetime import datetime
import cv2
from ultralytics import YOLO

from models.pydantic import Detection, DetectionEvent, BoundingBox
from config.settings import Settings


class DetectionModel:
    """Base class for detection models."""

    def __init__(self, model_path: str, confidence_threshold: float = 0.5):
        self.model_path = model_path
        self.confidence_threshold = confidence_threshold
        self.model: Optional[YOLO] = None
        self.is_loaded = False

    async def load(self) -> None:
        """Load the YOLO model."""
        if not self.is_loaded:
            self.model = YOLO(self.model_path)
            self.is_loaded = True

    async def process(self, frame: cv2.typing.MatLike) -> List[Detection]:
        """Run inference on a frame and return detections."""
        if not self.is_loaded or self.model is None:
            raise ValueError("Model not loaded")

        results = self.model(frame, conf=self.confidence_threshold, verbose=False)
        detections = []

        for result in results:
            for box in result.boxes:
                conf = float(box.conf[0])
                cls = int(box.cls[0])
                class_name = result.names[cls]

                detections.append(Detection(
                    bbox=BoundingBox(
                        x1=float(box.xyxy[0][0]),
                        y1=float(box.xyxy[0][1]),
                        x2=float(box.xyxy[0][2]),
                        y2=float(box.xyxy[0][3])
                    ),
                    confidence=conf,
                    class_name=class_name,
                    model_name=self.get_model_name()
                ))

        return detections

    def get_model_name(self) -> str:
        """Get the model name."""
        raise NotImplementedError


class YOLOPersonDetector(DetectionModel):
    """Person detection model using YOLO."""

    def __init__(self, model_path: str = "yolov8n.pt", confidence_threshold: float = 0.5):
        super().__init__(model_path, confidence_threshold)

    def get_model_name(self) -> str:
        return "yolo-person"


class YOLOFireDetector(DetectionModel):
    """Fire detection model using YOLO."""

    def __init__(self, model_path: str = "yolov8n-fire.pt", confidence_threshold: float = 0.5):
        super().__init__(model_path, confidence_threshold)

    def get_model_name(self) -> str:
        return "yolo-fire"


class DetectionEngine:
    """Manages multiple detection models and performs inference."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.models: Dict[str, DetectionModel] = {}
        self.enabled_models: set = set()

    def register_model(self, name: str, model: DetectionModel) -> None:
        """Register a detection model."""
        self.models[name] = model

    def enable_model(self, name: str) -> None:
        """Enable a detection model."""
        if name in self.models:
            self.enabled_models.add(name)

    def disable_model(self, name: str) -> None:
        """Disable a detection model."""
        if name in self.enabled_models:
            self.enabled_models.remove(name)

    async def load_all_models(self) -> None:
        """Load all registered models."""
        for name, model in self.models.items():
            if name in self.enabled_models:
                await model.load()

    async def process_frame(self, frame) -> List[DetectionEvent]:
        """Process a frame with all enabled models."""
        if not self.enabled_models:
            return []

        detection_events = []

        # Process models in parallel
        tasks = []
        for name in self.enabled_models:
            if name in self.models:
                tasks.append(self._process_with_model(name, frame))

        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Aggregate results
        for result in results:
            if isinstance(result, Exception):
                # Log error but continue with other models
                print(f"Model processing error: {result}")
                continue

            if isinstance(result, list):
                for detection in result:
                    detection_events.append(DetectionEvent(
                        camera_id="unknown",
                        model_name=detection.model_name,
                        detection=detection,
                        timestamp=datetime.now(),
                        priority="high" if "fire" in detection.model_name else "normal"
                    ))

        return detection_events

    async def _process_with_model(self, model_name: str, frame) -> List[Detection]:
        """Process a frame with a specific model."""
        model = self.models.get(model_name)
        if model is None:
            return []

        return await model.process(frame)
