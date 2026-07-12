"""
Configuration Settings
"""
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from pydantic import BaseModel, Field, field_validator
from pydantic_settings import BaseSettings
from typing import Optional, Dict, Any
from pathlib import Path
import yaml


class CameraConfig(BaseModel):
    """Configuration for a single camera source."""
    camera_id: str
    source_url: str
    source_type: str = Field(default="webcam")
    enabled: bool = Field(default=True)
    frame_rate: int = Field(default=30, ge=1, le=60)
    width: int = Field(default=640, ge=100, le=4096)
    height: int = Field(default=480, ge=100, le=4096)


class ModelConfig(BaseModel):
    """Configuration for a detection model."""
    model_path: str = Field(default="yolov8n.pt")
    confidence_threshold: float = Field(default=0.5, ge=0.0, le=1.0)
    enabled: bool = Field(default=True)


class ProcessingConfig(BaseModel):
    """Configuration for frame processing."""
    frame_queue_size: int = Field(default=30, ge=1, le=100)
    max_workers: int = Field(default=4, ge=1, le=16)
    frame_processing_rate: int = Field(default=30, ge=1, le=60)


class WebSocketConfig(BaseModel):
    """Configuration for WebSocket server."""
    host: str = Field(default="0.0.0.0")
    port: int = Field(default=8000, ge=1, le=65535)
    ping_interval: int = Field(default=25)
    ping_timeout: int = Field(default=20)
    max_connections: int = Field(default=100, ge=1)


class StorageConfig(BaseModel):
    """Configuration for data storage."""
    database_url: str = Field(default="sqlite:///./app.db")
    postgres_host: Optional[str] = None
    postgres_port: Optional[int] = None
    postgres_db: Optional[str] = None
    postgres_user: Optional[str] = None
    postgres_password: Optional[str] = None
    retention_days: int = Field(default=30, ge=1)
    retry_attempts: int = Field(default=3, ge=1)
    retry_delay_ms: int = Field(default=1000, ge=100)


class LoggingConfig(BaseModel):
    """Configuration for logging."""
    level: str = Field(default="INFO")
    format: str = Field(default="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
    file: str = Field(default="logs/app.log")
    max_bytes: int = Field(default=10485760)
    backup_count: int = Field(default=5)


class Settings(BaseSettings):
    """Main application settings."""
    cameras: Dict[str, CameraConfig] = {}
    models: Dict[str, ModelConfig] = {}
    processing: ProcessingConfig = ProcessingConfig()
    websocket: WebSocketConfig = WebSocketConfig()
    storage: StorageConfig = StorageConfig()
    logging: LoggingConfig = LoggingConfig()
    health_check: Optional[Dict[str, Any]] = None

    server_host: str = Field(default="0.0.0.0")
    server_port: int = Field(default=8000, ge=1, le=65535)

    class Config:
        env_file = ".env"
        env_nested_delimiter = "_"

    @classmethod
    def load_from_yaml(cls, config_path: str = "config/config.yaml") -> "Settings":
        """Load settings from YAML configuration file."""
        path = Path(config_path)
        if not path.exists():
            raise FileNotFoundError(f"Configuration file not found: {config_path}")

        with open(path) as f:
            config_data = yaml.safe_load(f)

        if config_data and "cameras" in config_data and isinstance(config_data["cameras"], list):
            cameras_dict = {}
            for cam in config_data["cameras"]:
                if "camera_id" in cam:
                    cameras_dict[cam["camera_id"]] = cam
            config_data["cameras"] = cameras_dict

        return cls(**config_data)


# Global settings instance
settings: Settings = None


def get_settings() -> Settings:
    """Get the global settings instance."""
    global settings
    if settings is None:
        settings = Settings.load_from_yaml()
    return settings
