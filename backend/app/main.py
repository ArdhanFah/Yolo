"""
AI CCTV Monitoring System - Main Application and APIs
"""
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import logging
import logging.config
import yaml
import asyncio
from pathlib import Path
from datetime import datetime
from typing import Optional, List

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware

from config.settings import Settings, get_settings, CameraConfig
from services.websocket_manager import WebSocketManager
from app.storage_service import StorageService
from app.detection_engine import DetectionEngine, YOLOPersonDetector, YOLOFireDetector
from app.video_stream_manager import VideoStreamManager
from app.background_tasks import ProcessingPipeline

# Load logging configuration
log_config_path = Path(__file__).parent.parent / "config" / "logging.yaml"
with open(log_config_path) as f:
    logging.config.dictConfig(yaml.safe_load(f))

logger = logging.getLogger(__name__)

app = FastAPI(
    title="AI CCTV Monitoring System API",
    description="Real-time video monitoring with AI-powered detection",
    version="0.1.0",
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize settings and WS Manager
settings = get_settings()
ws_manager = WebSocketManager()

# Global reference placeholder for other services
storage: Optional[StorageService] = None
detection_engine: Optional[DetectionEngine] = None
video_manager: Optional[VideoStreamManager] = None
pipeline: Optional[ProcessingPipeline] = None
pipeline_task: Optional[asyncio.Task] = None


def on_camera_status_change(camera_id: str, status: str, message: str):
    """Callback triggered on camera status change to broadcast status updates to WebSocket clients."""
    logger.info(f"Camera {camera_id} changed status to {status}: {message}")
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            loop.create_task(ws_manager.broadcast({
                "type": "camera_status",
                "data": {
                    "camera_id": camera_id,
                    "status": status,
                    "message": message
                }
            }))
    except Exception as e:
        logger.error(f"Failed to broadcast status change for camera {camera_id}: {e}")


@app.on_event("startup")
async def startup_event():
    global storage, detection_engine, video_manager, pipeline, pipeline_task
    logger.info("Initializing system services...")

    # Initialize storage service
    storage = StorageService(settings)

    # Initialize detection engine
    detection_engine = DetectionEngine(settings)
    
    # Load and register models
    person_detector = YOLOPersonDetector(
        model_path=settings.models.get("person_detector").model_path if "person_detector" in settings.models else "yolov8n.pt",
        confidence_threshold=settings.models.get("person_detector").confidence_threshold if "person_detector" in settings.models else 0.5
    )
    fire_detector = YOLOFireDetector(
        model_path=settings.models.get("fire_detector").model_path if "fire_detector" in settings.models else "yolov8n-fire.pt",
        confidence_threshold=settings.models.get("fire_detector").confidence_threshold if "fire_detector" in settings.models else 0.5
    )
    
    detection_engine.register_model("person_detector", person_detector)
    detection_engine.register_model("fire_detector", fire_detector)
    
    if "person_detector" in settings.models and settings.models["person_detector"].enabled:
        detection_engine.enable_model("person_detector")
    if "fire_detector" in settings.models and settings.models["fire_detector"].enabled:
        detection_engine.enable_model("fire_detector")
        
    await detection_engine.load_all_models()

    # Initialize VideoStreamManager
    video_manager = VideoStreamManager(settings, on_status_change=on_camera_status_change)
    
    # Add active cameras
    for camera_id, cam_config in settings.cameras.items():
        if cam_config.enabled:
            video_manager.add_camera(camera_id)

    # Initialize frame processing pipeline
    pipeline = ProcessingPipeline(settings, detection_engine, video_manager, ws_manager, storage)
    pipeline_task = asyncio.create_task(pipeline.start())
    logger.info("Startup complete. Background processing loop started.")


@app.on_event("shutdown")
async def shutdown_event():
    global video_manager, pipeline, storage
    logger.info("Shutting down services...")
    if pipeline:
        await pipeline.stop()
    if video_manager:
        video_manager.stop_all()
    if storage:
        storage.stop()
    logger.info("Shutdown complete.")


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    cameras_status = {}
    if video_manager:
        for camera_id in settings.cameras.keys():
            cameras_status[camera_id] = video_manager.get_camera_status(camera_id)

    return {
        "status": "healthy",
        "version": "0.1.0",
        "camera_count": len(settings.cameras),
        "cameras": cameras_status
    }


@app.get("/api/config")
async def get_config():
    """Get current configuration values."""
    return settings.model_dump(exclude=["database_url", "postgres_password"])


@app.get("/api/cameras")
async def list_cameras():
    """List all camera sources."""
    return [
        {
            "camera_id": cam.camera_id,
            "source_url": cam.source_url,
            "source_type": cam.source_type,
            "enabled": cam.enabled,
            "status": video_manager.get_camera_status(cam.camera_id) if video_manager else "offline"
        }
        for cam in settings.cameras.values()
    ]


@app.post("/api/cameras")
async def add_camera(config: CameraConfig):
    """Add and start a new camera source."""
    settings.cameras[config.camera_id] = config
    if video_manager and config.enabled:
        video_manager.add_camera(config.camera_id)
    return {"status": "success", "camera_id": config.camera_id}


@app.delete("/api/cameras/{camera_id}")
async def remove_camera(camera_id: str):
    """Remove and stop a camera source."""
    if camera_id in settings.cameras:
        del settings.cameras[camera_id]
    if video_manager:
        video_manager.remove_camera(camera_id)
    return {"status": "success"}


@app.get("/api/detections")
async def query_detections(
    camera_id: Optional[str] = None,
    model_name: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    limit: int = 50,
    offset: int = 0
):
    """Query detection events history with filters."""
    if not storage:
        raise HTTPException(status_code=503, detail="Storage service unavailable")
        
    start_dt = None
    if start_date:
        try:
            start_dt = datetime.fromisoformat(start_date)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid start_date format. Use ISO format (e.g. YYYY-MM-DDTHH:MM:SS)")
            
    end_dt = None
    if end_date:
        try:
            end_dt = datetime.fromisoformat(end_date)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid end_date format. Use ISO format (e.g. YYYY-MM-DDTHH:MM:SS)")

    return storage.get_detections(
        camera_id=camera_id,
        model_name=model_name,
        start_date=start_dt,
        end_date=end_dt,
        limit=limit,
        offset=offset
    )


@app.get("/api/detections/{id}")
async def get_detection(id: str):
    """Get single detection details."""
    if not storage:
        raise HTTPException(status_code=503, detail="Storage service unavailable")
    evt = storage.repository.get_detection_by_id(id)
    if not evt:
        raise HTTPException(status_code=404, detail="Detection not found")
    return evt


@app.get("/api/metrics")
async def get_metrics():
    """Retrieve current performance metrics."""
    if not pipeline:
        return []
    return [m.model_dump(mode="json") for m in pipeline.get_metrics()]


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint for real-time detection events and video frames."""
    await ws_manager.connect(websocket)
    try:
        while True:
            # Handle incoming messages or heartbeat checks
            data = await websocket.receive_text()
            logger.debug(f"Received message: {data}")
    except WebSocketDisconnect:
        logger.info("WebSocket client disconnected")
        await ws_manager.disconnect(websocket)
