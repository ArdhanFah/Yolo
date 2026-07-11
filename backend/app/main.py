"""
AI CCTV Monitoring System - Main Application
"""
import logging
import logging.config
import yaml
from pathlib import Path
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from config.settings import Settings
from services.websocket_manager import WebSocketManager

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

# Initialize services
settings = Settings()
ws_manager = WebSocketManager()


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "version": "0.1.0",
        "camera_count": len(settings.cameras),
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
        }
        for cam in settings.cameras.values()
    ]


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint for real-time detection events."""
    await ws_manager.connect(websocket)
    try:
        while True:
            # Handle incoming messages (e.g., commands)
            data = await websocket.receive_text()
            logger.debug(f"Received message: {data}")
    except WebSocketDisconnect:
        logger.info("WebSocket client disconnected")
        ws_manager.disconnect(websocket)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=settings.server_host, port=settings.server_port)
