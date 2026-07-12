"""
Detection Engine - Manages YOLO models and performs inference with graceful fallback support
"""
import asyncio
import logging
from typing import List, Dict, Optional
from datetime import datetime
import cv2
import random

try:
    from ultralytics import YOLO
    ULTRALYTICS_AVAILABLE = True
except ImportError:
    ULTRALYTICS_AVAILABLE = False

from models.pydantic import Detection, DetectionEvent, BoundingBox
from config.settings import Settings

logger = logging.getLogger(__name__)


class DetectionModel:
    """Base class for detection models with dummy mock fallback."""

    def __init__(self, model_path: str, confidence_threshold: float = 0.5):
        self.model_path = model_path
        self.confidence_threshold = confidence_threshold
        self.model = None
        self.is_loaded = False
        self.use_fallback = False

    async def load(self) -> None:
        """Load the YOLO model, falling back to mock generator if unavailable."""
        if self.is_loaded:
            return

        if not ULTRALYTICS_AVAILABLE:
            logger.warning(f"Ultralytics YOLO not installed. Using mock fallback for model {self.get_model_name()}")
            self.use_fallback = True
            self.is_loaded = True
            return

        try:
            # Load YOLO in a thread-safe way
            loop = asyncio.get_running_loop()
            self.model = await loop.run_in_executor(None, YOLO, self.model_path)
            self.is_loaded = True
            logger.info(f"Successfully loaded YOLO model: {self.model_path}")
        except Exception as e:
            logger.warning(f"Failed to load YOLO model weights '{self.model_path}': {e}. Using mock fallback.")
            self.use_fallback = True
            self.is_loaded = True

    async def process(self, frame: cv2.typing.MatLike) -> List[Detection]:
        """Run inference on a frame and return detections."""
        if not self.is_loaded:
            raise ValueError("Model not loaded")

        if self.use_fallback:
            return self._generate_mock_detections(frame)

        try:
            loop = asyncio.get_running_loop()
            # YOLO inference can block, so run in executor
            results = await loop.run_in_executor(
                None, 
                lambda: self.model(frame, conf=self.confidence_threshold, verbose=False)
            )
            
            detections = []
            for result in results:
                if not hasattr(result, 'boxes') or result.boxes is None:
                    continue
                for box in result.boxes:
                    conf = float(box.conf[0])
                    cls = int(box.cls[0])
                    class_name = result.names[cls]

                    # Map coordinates
                    xyxy = box.xyxy[0]
                    detections.append(Detection(
                        bbox=BoundingBox(
                            x1=float(xyxy[0]),
                            y1=float(xyxy[1]),
                            x2=float(xyxy[2]),
                            y2=float(xyxy[3])
                        ),
                        confidence=conf,
                        class_name=class_name,
                        model_name=self.get_model_name()
                    ))
            return detections
        except Exception as e:
            logger.error(f"Error during YOLO model inference: {e}. Falling back to mock.")
            return self._generate_mock_detections(frame)

    def _generate_mock_detections(self, frame: cv2.typing.MatLike) -> List[Detection]:
        """Generate mock detections for testing and development environments."""
        import os
        if os.environ.get("MOCK_DETECTION", "").lower() != "true":
            return []

        detections = []
        h, w = frame.shape[:2] if hasattr(frame, 'shape') else (480, 640)

        # Generate a mock detection 20% of the time to simulate active CCTV event logs
        if random.random() < 0.2:
            model_name = self.get_model_name()
            if model_name == "yolo-person":
                detections.append(Detection(
                    bbox=BoundingBox(
                        x1=w * 0.25,
                        y1=h * 0.2,
                        x2=w * 0.55,
                        y2=h * 0.8
                    ),
                    confidence=0.89,
                    class_name="person",
                    model_name=model_name
                ))
            elif model_name == "yolo-fire":
                detections.append(Detection(
                    bbox=BoundingBox(
                        x1=w * 0.6,
                        y1=h * 0.5,
                        x2=w * 0.85,
                        y2=h * 0.85
                    ),
                    confidence=0.92,
                    class_name="fire",
                    model_name=model_name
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

        # Process models in parallel
        tasks = []
        enabled_list = list(self.enabled_models)
        for name in enabled_list:
            if name in self.models:
                tasks.append(self._process_with_model(name, frame))

        results = await asyncio.gather(*tasks, return_exceptions=True)

        detection_events = []
        # Aggregate results
        for idx, result in enumerate(results):
            model_key = enabled_list[idx]
            model_instance = self.models.get(model_key)
            model_name = model_instance.get_model_name() if model_instance else "unknown"

            if isinstance(result, Exception):
                logger.error(f"Model {model_name} processing error: {result}")
                continue

            if isinstance(result, list):
                for detection in result:
                    # In Pydantic v2, we initialize DetectionEvent and set priority automatically
                    detection_events.append(DetectionEvent(
                        camera_id="unknown",
                        model_name=model_name,
                        detection=detection,
                        timestamp=datetime.now(),
                        priority="high" if "fire" in model_name else "normal"
                    ))

        return detection_events

    async def _process_with_model(self, model_name: str, frame) -> List[Detection]:
        """Process a frame with a specific model."""
        model = self.models.get(model_name)
        if model is None:
            return []

        return await model.process(frame)
