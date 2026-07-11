# Design Document: AI CCTV Monitoring System

## Overview

The AI CCTV Monitoring System is a full-stack web application built with a **React frontend** and **FastAPI backend** that provides real-time video monitoring with AI-powered object detection. The system processes video streams from webcams and RTSP cameras, applies YOLO-based detection models (person and fire detection), and delivers detection results to users through a responsive web dashboard with sub-500ms latency.

### Key Design Decisions

1. **Asynchronous Processing Architecture**: FastAPI with async/await patterns and background task queues to prevent blocking during model inference
2. **WebSocket-Based Real-Time Communication**: Persistent bidirectional connections for streaming detection events with minimal overhead
3. **Modular Detection Engine**: Plugin-based architecture using abstract base classes for easy integration of new YOLO models
4. **Thread-Safe Video Capture**: Dedicated threads for each camera source to handle OpenCV's blocking I/O operations
5. **Message-Based Decoupling**: Queues between video capture, inference, and transmission layers for independent scaling

### Technology Stack

**Backend:**
- FastAPI (web framework with native WebSocket support)
- OpenCV (video capture and frame processing)
- Ultralytics YOLO (person and fire detection models)
- SQLAlchemy (ORM for detection history)
- Redis (task queue for async processing)
- Pydantic (data validation and serialization)

**Frontend:**
- React 18 (UI framework)
- Canvas API (video rendering with detection overlays)
- WebSocket API (real-time event streaming)
- Axios (HTTP client for history queries)
- Material-UI or Tailwind CSS (UI components)

**Infrastructure:**
- PostgreSQL or SQLite (detection history storage)
- Docker (containerization)
- Nginx (reverse proxy for production)

## Architecture

### High-Level Architecture

```mermaid
graph TB
    subgraph Frontend["React Frontend Dashboard"]
        UI[UI Components]
        WS_CLIENT[WebSocket Client]
        VIDEO_RENDER[Video Canvas Renderer]
        HISTORY_UI[History Browser]
    end
    
    subgraph Backend["FastAPI Backend"]
        API[REST API Endpoints]
        WS_SERVER[WebSocket Server]
        VIDEO_MGR[Video Stream Manager]
        DETECTION_ENGINE[Detection Engine]
        STORAGE[Storage Service]
    end
    
    subgraph Sources["Video Sources"]
        WEBCAM[Webcam]
        RTSP[RTSP Camera]
    end
    
    subgraph Models["YOLO Models"]
        PERSON[Person Detector]
        FIRE[Fire Detector]
    end
    
    subgraph Data["Data Layer"]
        DB[(Database)]
        QUEUE[Task Queue]
    end
    
    WEBCAM -->|Video Frames| VIDEO_MGR
    RTSP -->|Video Frames| VIDEO_MGR
    VIDEO_MGR -->|Frame Queue| DETECTION_ENGINE
    DETECTION_ENGINE -->|Load Models| PERSON
    DETECTION_ENGINE -->|Load Models| FIRE
    DETECTION_ENGINE -->|Detection Events| WS_SERVER
    DETECTION_ENGINE -->|Detection Events| STORAGE
    STORAGE --> DB
    VIDEO_MGR --> QUEUE
    WS_SERVER -->|JSON Events| WS_CLIENT
    WS_CLIENT --> VIDEO_RENDER
    UI -->|HTTP Requests| API
    API --> STORAGE
    HISTORY_UI -->|Query Events| API
```

### Component Interaction Flow

**Real-Time Detection Flow:**

1. **Video Capture Thread** (per camera): Continuously reads frames from camera source into thread-safe queue
2. **Frame Processing Worker**: Retrieves frames from queue, dispatches to Detection Engine
3. **Detection Engine**: Runs all enabled YOLO models in parallel using asyncio, aggregates results
4. **Event Publisher**: Publishes Detection Events to WebSocket clients and Storage Service
5. **Frontend Renderer**: Receives events via WebSocket, overlays bounding boxes on canvas in <200ms

**Historical Query Flow:**

1. User applies filters in History Browser UI
2. Frontend sends HTTP GET request to `/api/detections` with query parameters
3. Storage Service queries database with indexed filters
4. Backend returns paginated JSON results
5. Frontend renders detection list with thumbnails

### Key Architectural Patterns

1. **Producer-Consumer with Queues**: Video capture (producer) → Frame queue → Inference workers (consumers)
2. **Fan-Out Messaging**: Single detection event → Multiple subscribers (WebSocket clients, storage, logging)
3. **Plugin Architecture**: Abstract `DetectionModel` base class with `load()`, `process()`, `format_results()` methods
4. **Connection Manager Pattern**: Centralized WebSocket connection pool with automatic reconnection
5. **Repository Pattern**: Database access abstracted behind `DetectionRepository` interface

## Components and Interfaces

### Backend Components

#### 1. Video Stream Manager

**Responsibility**: Manages camera connections and frame capture

```python
class CameraSource:
    """Represents a single video source (webcam or RTSP)"""
    
    def __init__(self, source_id: str, source_url: str, source_type: str):
        self.source_id = source_id
        self.source_url = source_url  # 0 for webcam, rtsp://... for RTSP
        self.source_type = source_type  # "webcam" | "rtsp"
        self.capture: Optional[cv2.VideoCapture] = None
        self.frame_queue: queue.Queue = queue.Queue(maxsize=30)
        self.is_active: bool = False
        self.capture_thread: Optional[threading.Thread] = None
    
    def start(self) -> bool:
        """Initialize capture and start frame reading thread"""
        pass
    
    def stop(self):
        """Release resources and stop thread"""
        pass
    
    def _capture_loop(self):
        """Background thread that continuously reads frames"""
        pass
    
    def get_frame(self) -> Optional[np.ndarray]:
        """Retrieve latest frame from queue (non-blocking)"""
        pass


class VideoStreamManager:
    """Manages multiple camera sources"""
    
    def __init__(self):
        self.cameras: Dict[str, CameraSource] = {}
        self.active_sources: Set[str] = set()
    
    async def add_camera(self, source_id: str, source_url: str, source_type: str) -> bool:
        """Add and validate new camera source"""
        pass
    
    async def remove_camera(self, source_id: str):
        """Stop and remove camera source"""
        pass
    
    async def get_all_frames(self) -> Dict[str, np.ndarray]:
        """Retrieve latest frame from all active cameras"""
        pass
```

**Key Design Points:**
- Each camera runs in separate thread to prevent blocking (OpenCV reads are synchronous)
- Frame queue with max size prevents memory overflow if processing lags
- Non-blocking `get_frame()` returns None if queue empty
- Connection validation before accepting new sources

#### 2. Detection Engine

**Responsibility**: Coordinates model loading and inference execution

```python
from abc import ABC, abstractmethod

class DetectionModel(ABC):
    """Abstract base class for all detection models"""
    
    def __init__(self, model_path: str, confidence_threshold: float):
        self.model_path = model_path
        self.confidence_threshold = confidence_threshold
        self.model = None
        self.is_loaded = False
    
    @abstractmethod
    def load(self):
        """Load model weights into memory"""
        pass
    
    @abstractmethod
    def process(self, frame: np.ndarray) -> List[Detection]:
        """Run inference on frame, return detections above threshold"""
        pass
    
    @abstractmethod
    def get_model_name(self) -> str:
        """Return model identifier"""
        pass


class YOLOPersonDetector(DetectionModel):
    """YOLO-based person detection implementation"""
    
    def load(self):
        from ultralytics import YOLO
        self.model = YOLO(self.model_path)
        self.is_loaded = True
    
    def process(self, frame: np.ndarray) -> List[Detection]:
        results = self.model(frame, conf=self.confidence_threshold)
        detections = []
        for result in results:
            for box in result.boxes:
                if box.cls == 0:  # Person class
                    detections.append(Detection(
                        bbox=box.xyxy[0].tolist(),
                        confidence=float(box.conf),
                        class_name="person"
                    ))
        return detections
    
    def get_model_name(self) -> str:
        return "yolo-person"


class YOLOFireDetector(DetectionModel):
    """YOLO-based fire detection implementation"""
    
    def load(self):
        from ultralytics import YOLO
        self.model = YOLO(self.model_path)
        self.is_loaded = True
    
    def process(self, frame: np.ndarray) -> List[Detection]:
        results = self.model(frame, conf=self.confidence_threshold)
        detections = []
        for result in results:
            for box in result.boxes:
                detections.append(Detection(
                    bbox=box.xyxy[0].tolist(),
                    confidence=float(box.conf),
                    class_name="fire"
                ))
        return detections
    
    def get_model_name(self) -> str:
        return "yolo-fire"


class DetectionEngine:
    """Coordinates model execution and result aggregation"""
    
    def __init__(self):
        self.models: Dict[str, DetectionModel] = {}
        self.enabled_models: Set[str] = set()
    
    def register_model(self, model: DetectionModel):
        """Register a new detection model"""
        model_name = model.get_model_name()
        self.models[model_name] = model
        self.enabled_models.add(model_name)
    
    def disable_model(self, model_name: str):
        """Disable model without removing it"""
        self.enabled_models.discard(model_name)
    
    def enable_model(self, model_name: str):
        """Enable previously disabled model"""
        if model_name in self.models:
            self.enabled_models.add(model_name)
    
    async def process_frame(self, camera_id: str, frame: np.ndarray) -> List[DetectionEvent]:
        """Run all enabled models on frame in parallel"""
        tasks = []
        for model_name in self.enabled_models:
            model = self.models[model_name]
            # Run in thread pool to prevent blocking asyncio loop
            task = asyncio.get_event_loop().run_in_executor(
                None, model.process, frame
            )
            tasks.append((model_name, task))
        
        all_detections = []
        for model_name, task in tasks:
            try:
                detections = await task
                for detection in detections:
                    event = DetectionEvent(
                        camera_id=camera_id,
                        model_name=model_name,
                        detection=detection,
                        timestamp=datetime.utcnow()
                    )
                    all_detections.append(event)
            except Exception as e:
                logger.error(f"Model {model_name} failed: {e}")
                continue
        
        return all_detections
```

**Key Design Points:**
- Abstract base class enforces consistent interface for all models
- Models run in thread pool executor to prevent blocking asyncio event loop
- Model registration is dynamic - new models added without modifying engine
- Errors in one model don't affect others (try/except per model)
- Parallel execution improves throughput for multiple models

#### 3. WebSocket Service

**Responsibility**: Manages WebSocket connections and broadcasts detection events

```python
class ConnectionManager:
    """Manages WebSocket connections for real-time updates"""
    
    def __init__(self):
        self.active_connections: List[WebSocket] = []
        self.connection_lock = asyncio.Lock()
    
    async def connect(self, websocket: WebSocket):
        """Accept new WebSocket connection"""
        await websocket.accept()
        async with self.connection_lock:
            self.active_connections.append(websocket)
    
    async def disconnect(self, websocket: WebSocket):
        """Remove closed connection"""
        async with self.connection_lock:
            self.active_connections.remove(websocket)
    
    async def broadcast(self, message: dict):
        """Send message to all connected clients"""
        disconnected = []
        async with self.connection_lock:
            for connection in self.active_connections:
                try:
                    await connection.send_json(message)
                except Exception as e:
                    logger.warning(f"Failed to send to client: {e}")
                    disconnected.append(connection)
        
        # Clean up failed connections
        for conn in disconnected:
            await self.disconnect(conn)
    
    async def send_to_client(self, websocket: WebSocket, message: dict):
        """Send message to specific client"""
        try:
            await websocket.send_json(message)
        except Exception as e:
            logger.error(f"Send failed: {e}")
            await self.disconnect(websocket)


class WebSocketService:
    """High-level WebSocket service interface"""
    
    def __init__(self, connection_manager: ConnectionManager):
        self.connection_manager = connection_manager
    
    async def publish_detection_event(self, event: DetectionEvent):
        """Broadcast detection event to all clients"""
        message = {
            "type": "detection",
            "data": event.dict(),
            "timestamp": event.timestamp.isoformat()
        }
        await self.connection_manager.broadcast(message)
    
    async def publish_camera_status(self, camera_id: str, status: str):
        """Notify clients of camera status changes"""
        message = {
            "type": "camera_status",
            "camera_id": camera_id,
            "status": status,
            "timestamp": datetime.utcnow().isoformat()
        }
        await self.connection_manager.broadcast(message)
```

**Key Design Points:**
- Connection manager uses lock for thread-safe connection list management
- Failed sends trigger automatic connection cleanup
- Message types tagged for frontend routing
- JSON serialization handles datetime/numpy types via Pydantic

#### 4. Storage Service

**Responsibility**: Persists detection events to database

```python
class DetectionRepository:
    """Data access layer for detection events"""
    
    def __init__(self, db_session: Session):
        self.db = db_session
    
    async def save_detection(self, event: DetectionEvent) -> int:
        """Save detection event to database"""
        db_event = DetectionEventModel(
            camera_id=event.camera_id,
            model_name=event.model_name,
            class_name=event.detection.class_name,
            confidence=event.detection.confidence,
            bbox_x1=event.detection.bbox[0],
            bbox_y1=event.detection.bbox[1],
            bbox_x2=event.detection.bbox[2],
            bbox_y2=event.detection.bbox[3],
            timestamp=event.timestamp,
            priority="high" if event.model_name == "yolo-fire" else "normal"
        )
        self.db.add(db_event)
        await self.db.commit()
        await self.db.refresh(db_event)
        return db_event.id
    
    async def query_detections(
        self,
        camera_id: Optional[str] = None,
        model_name: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        limit: int = 50,
        offset: int = 0
    ) -> List[DetectionEvent]:
        """Query detection events with filters"""
        query = self.db.query(DetectionEventModel)
        
        if camera_id:
            query = query.filter(DetectionEventModel.camera_id == camera_id)
        if model_name:
            query = query.filter(DetectionEventModel.model_name == model_name)
        if start_date:
            query = query.filter(DetectionEventModel.timestamp >= start_date)
        if end_date:
            query = query.filter(DetectionEventModel.timestamp <= end_date)
        
        query = query.order_by(DetectionEventModel.timestamp.desc())
        query = query.limit(limit).offset(offset)
        
        results = await query.all()
        return [self._to_domain_model(r) for r in results]
    
    def _to_domain_model(self, db_event: DetectionEventModel) -> DetectionEvent:
        """Convert database model to domain model"""
        pass


class StorageService:
    """High-level storage operations"""
    
    def __init__(self, repository: DetectionRepository):
        self.repository = repository
        self.retry_queue: asyncio.Queue = asyncio.Queue()
        self.max_retries = 3
    
    async def persist_detection(self, event: DetectionEvent):
        """Save detection with retry logic"""
        for attempt in range(self.max_retries):
            try:
                await self.repository.save_detection(event)
                return
            except Exception as e:
                logger.warning(f"Save attempt {attempt + 1} failed: {e}")
                if attempt == self.max_retries - 1:
                    await self.retry_queue.put(event)
                await asyncio.sleep(2 ** attempt)  # Exponential backoff
```

**Key Design Points:**
- Repository pattern decouples storage logic from business logic
- Retry queue for failed saves prevents data loss
- Database indexes on `timestamp`, `camera_id`, `model_name` for fast queries
- Pagination support for large result sets

### Frontend Components

#### 1. Video Canvas Renderer

**Responsibility**: Displays video with detection overlays

```jsx
import React, { useEffect, useRef, useState } from 'react';

const VideoCanvas = ({ cameraId, websocketUrl }) => {
  const canvasRef = useRef(null);
  const [detections, setDetections] = useState([]);
  const [frameRate, setFrameRate] = useState(0);
  const wsRef = useRef(null);
  
  useEffect(() => {
    // Initialize WebSocket connection
    const ws = new WebSocket(websocketUrl);
    wsRef.current = ws;
    
    ws.onmessage = (event) => {
      const message = JSON.parse(event.data);
      
      if (message.type === 'detection' && message.data.camera_id === cameraId) {
        setDetections(prev => [...prev, message.data]);
      } else if (message.type === 'frame' && message.data.camera_id === cameraId) {
        renderFrame(message.data.frame, detections);
      }
    };
    
    ws.onerror = (error) => {
      console.error('WebSocket error:', error);
    };
    
    ws.onclose = () => {
      // Exponential backoff reconnection
      setTimeout(() => {
        console.log('Reconnecting...');
        // Reinitialize connection
      }, 1000);
    };
    
    return () => {
      ws.close();
    };
  }, [cameraId, websocketUrl]);
  
  const renderFrame = (frameData, currentDetections) => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    
    const ctx = canvas.getContext('2d');
    const img = new Image();
    
    img.onload = () => {
      // Clear canvas
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      
      // Draw video frame
      ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
      
      // Draw detection bounding boxes
      currentDetections.forEach(detection => {
        const [x1, y1, x2, y2] = detection.detection.bbox;
        const width = x2 - x1;
        const height = y2 - y1;
        
        // Set color based on detection type
        ctx.strokeStyle = detection.model_name === 'yolo-fire' ? '#FF0000' : '#00FF00';
        ctx.lineWidth = 3;
        
        // Draw bounding box
        ctx.strokeRect(x1, y1, width, height);
        
        // Draw label
        ctx.fillStyle = ctx.strokeStyle;
        ctx.fillRect(x1, y1 - 25, 150, 25);
        ctx.fillStyle = '#FFFFFF';
        ctx.font = '16px Arial';
        ctx.fillText(
          `${detection.detection.class_name} (${(detection.detection.confidence * 100).toFixed(1)}%)`,
          x1 + 5,
          y1 - 7
        );
      });
      
      // Clear old detections (keep only last 500ms)
      const now = Date.now();
      setDetections(prev => 
        prev.filter(d => now - new Date(d.timestamp).getTime() < 500)
      );
    };
    
    img.src = `data:image/jpeg;base64,${frameData}`;
  };
  
  return (
    <div className="video-container">
      <canvas 
        ref={canvasRef} 
        width={800} 
        height={600}
        className="video-canvas"
      />
      <div className="video-stats">
        <span>Camera: {cameraId}</span>
        <span>FPS: {frameRate}</span>
      </div>
    </div>
  );
};

export default VideoCanvas;
```

#### 2. Detection History Browser

**Responsibility**: Query and display historical detection events

```jsx
import React, { useState, useEffect } from 'react';
import axios from 'axios';

const DetectionHistory = ({ apiBaseUrl }) => {
  const [detections, setDetections] = useState([]);
  const [filters, setFilters] = useState({
    cameraId: '',
    modelName: '',
    startDate: '',
    endDate: '',
  });
  const [page, setPage] = useState(0);
  const [loading, setLoading] = useState(false);
  
  const fetchDetections = async () => {
    setLoading(true);
    try {
      const response = await axios.get(`${apiBaseUrl}/api/detections`, {
        params: {
          camera_id: filters.cameraId || undefined,
          model_name: filters.modelName || undefined,
          start_date: filters.startDate || undefined,
          end_date: filters.endDate || undefined,
          limit: 50,
          offset: page * 50,
        }
      });
      setDetections(response.data.detections);
    } catch (error) {
      console.error('Failed to fetch detections:', error);
    } finally {
      setLoading(false);
    }
  };
  
  useEffect(() => {
    fetchDetections();
  }, [filters, page]);
  
  const exportToCSV = () => {
    const csv = detections.map(d => 
      `${d.timestamp},${d.camera_id},${d.model_name},${d.detection.class_name},${d.detection.confidence}`
    ).join('\n');
    
    const blob = new Blob([csv], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'detections.csv';
    a.click();
  };
  
  return (
    <div className="history-browser">
      <div className="filters">
        <input 
          type="text" 
          placeholder="Camera ID" 
          value={filters.cameraId}
          onChange={(e) => setFilters({...filters, cameraId: e.target.value})}
        />
        <select 
          value={filters.modelName}
          onChange={(e) => setFilters({...filters, modelName: e.target.value})}
        >
          <option value="">All Models</option>
          <option value="yolo-person">Person</option>
          <option value="yolo-fire">Fire</option>
        </select>
        <input 
          type="date" 
          value={filters.startDate}
          onChange={(e) => setFilters({...filters, startDate: e.target.value})}
        />
        <input 
          type="date" 
          value={filters.endDate}
          onChange={(e) => setFilters({...filters, endDate: e.target.value})}
        />
        <button onClick={fetchDetections}>Apply Filters</button>
        <button onClick={exportToCSV}>Export CSV</button>
      </div>
      
      {loading ? (
        <div>Loading...</div>
      ) : (
        <div className="detection-list">
          {detections.map((detection, idx) => (
            <div key={idx} className="detection-item">
              <span>{new Date(detection.timestamp).toLocaleString()}</span>
              <span>{detection.camera_id}</span>
              <span>{detection.detection.class_name}</span>
              <span>{(detection.detection.confidence * 100).toFixed(1)}%</span>
            </div>
          ))}
        </div>
      )}
      
      <div className="pagination">
        <button disabled={page === 0} onClick={() => setPage(page - 1)}>Previous</button>
        <span>Page {page + 1}</span>
        <button onClick={() => setPage(page + 1)}>Next</button>
      </div>
    </div>
  );
};

export default DetectionHistory;
```

## Data Models

### Detection Event Model

```python
from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime

class Detection(BaseModel):
    """Single object detection result"""
    bbox: List[float] = Field(..., description="Bounding box [x1, y1, x2, y2]")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Detection confidence score")
    class_name: str = Field(..., description="Detected object class")

class DetectionEvent(BaseModel):
    """Complete detection event with metadata"""
    camera_id: str = Field(..., description="Source camera identifier")
    model_name: str = Field(..., description="Detection model used")
    detection: Detection
    timestamp: datetime
    priority: str = Field(default="normal", description="Event priority (normal|high)")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }

class CameraStatus(BaseModel):
    """Camera connection status"""
    camera_id: str
    status: str  # "online" | "offline" | "error"
    last_frame_time: Optional[datetime]
    frame_rate: float
    
class PerformanceMetrics(BaseModel):
    """System performance metrics"""
    camera_id: str
    average_frame_time: float  # milliseconds
    current_fps: float
    model_processing_times: dict  # model_name -> avg_time_ms
```

### Database Schema

```sql
-- Detection events table
CREATE TABLE detection_events (
    id SERIAL PRIMARY KEY,
    camera_id VARCHAR(100) NOT NULL,
    model_name VARCHAR(50) NOT NULL,
    class_name VARCHAR(50) NOT NULL,
    confidence FLOAT NOT NULL,
    bbox_x1 FLOAT NOT NULL,
    bbox_y1 FLOAT NOT NULL,
    bbox_x2 FLOAT NOT NULL,
    bbox_y2 FLOAT NOT NULL,
    timestamp TIMESTAMP NOT NULL,
    priority VARCHAR(20) DEFAULT 'normal',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Indexes for fast queries
CREATE INDEX idx_camera_timestamp ON detection_events(camera_id, timestamp DESC);
CREATE INDEX idx_model_timestamp ON detection_events(model_name, timestamp DESC);
CREATE INDEX idx_timestamp ON detection_events(timestamp DESC);
CREATE INDEX idx_priority ON detection_events(priority, timestamp DESC);

-- Camera sources table
CREATE TABLE camera_sources (
    id SERIAL PRIMARY KEY,
    camera_id VARCHAR(100) UNIQUE NOT NULL,
    source_url VARCHAR(500) NOT NULL,
    source_type VARCHAR(20) NOT NULL,  -- 'webcam' or 'rtsp'
    is_active BOOLEAN DEFAULT true,
    last_seen TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Configuration table
CREATE TABLE system_config (
    key VARCHAR(100) PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system—essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

Before defining properties, I need to assess whether property-based testing (PBT) is appropriate for this system:

**PBT Applicability Assessment:**

This system involves:
- Real-time video processing with external camera dependencies
- YOLO model inference (computationally expensive, requires GPU)
- WebSocket communication (network I/O)
- Database persistence
- UI rendering with Canvas API

Most components have significant external dependencies or side effects, making pure property-based testing challenging. However, **some core logic components are suitable for PBT**:

1. **Detection Event Serialization** (pure data transformation)
2. **Detection Validation Logic** (pure function: confidence threshold, bbox validation)
3. **Query Filter Construction** (pure function: building database queries from parameters)

**I will write properties only for these testable pure functions, and skip properties for components that involve external systems (camera I/O, model inference, WebSocket transmission, database queries).**

### Property 1: Camera URL Validation

*For any* camera source URL string, the validation function SHALL correctly identify valid webcam indices (integers) and valid RTSP URLs (starting with "rtsp://") and reject all other formats.

**Validates: Requirements 1.3**

### Property 2: Confidence Threshold Event Creation

*For any* detection result with a confidence score, the detection engine SHALL create a Detection_Event if and only if the confidence score exceeds the configured threshold (0.5 by default).

**Validates: Requirements 2.3, 3.3**

### Property 3: Detection Event Validation

*For any* detection event object, the validation function SHALL verify that all required fields (camera_id, model_name, class_name, confidence, bbox coordinates, timestamp) are present, non-null, and have valid types before accepting the event for storage.

**Validates: Requirements 2.4, 2.5, 3.4**

### Property 4: Fire Detection Priority Assignment

*For any* detection event generated by the fire detection model, the system SHALL assign priority status "high" to that event, while all other detection events receive priority status "normal".

**Validates: Requirements 3.5**

### Property 5: Detection Event Serialization Round-Trip

*For any* valid Detection_Event object, serializing to JSON and then deserializing back SHALL produce an equivalent Detection_Event with all field values preserved (confidence scores within floating-point precision, timestamps equivalent, bounding boxes identical).

**Validates: Requirements 5.4, 5.5**

### Property 6: Query Filter Construction

*For any* combination of optional query parameters (camera_id, model_name, start_date, end_date), the query builder SHALL construct a valid database query that includes only the filters corresponding to provided parameters and excludes filters for absent parameters.

**Validates: Requirements 6.4**

### Property 7: CSV Export Format Preservation

*For any* list of Detection_Events, exporting to CSV format SHALL produce a valid CSV string where each row contains all detection event fields in the correct order, and parsing the CSV back SHALL recover all field values exactly (within appropriate precision for numeric types).

**Validates: Requirements 7.5**

### Property 8: Model Execution Filtering

*For any* set of registered detection models and any model enable/disable configuration, the detection engine SHALL execute only the models marked as enabled in the configuration and SHALL skip all models marked as disabled.

**Validates: Requirements 8.5**

### Property 9: Configuration Validation

*For any* configuration object with missing required fields or fields with invalid types (e.g., non-numeric confidence threshold, malformed camera URL), the validation function SHALL reject the configuration and return specific error messages identifying each validation failure.

**Validates: Requirements 11.4**

### Property 10: Detection Event Aggregation

*For any* set of detection results from multiple models processing the same video frame, the aggregation function SHALL produce a combined list containing all detections from all models with no detections lost or duplicated, preserving the source model name for each detection.

**Validates: Requirements 12.4**

## Error Handling


### Error Classification

**Recoverable Errors** (retry with backoff):
- Camera connection failures
- Database connection timeouts
- WebSocket transmission errors
- Temporary model loading failures

**Non-Recoverable Errors** (log and continue):
- Model inference crashes on specific frames
- Malformed detection results
- Invalid video frame data

**Fatal Errors** (system shutdown):
- Configuration file missing or completely invalid
- All camera sources permanently unavailable
- Database schema version mismatch

### Error Handling Strategies

**Camera Source Errors:**
```python
async def handle_camera_error(camera_id: str, error: Exception):
    """Handle camera connection failures with retry logic"""
    logger.error(f"Camera {camera_id} error: {error}")
    
    retry_count = 0
    max_retries = 30  # 5 minutes at 10 second intervals
    
    while retry_count < max_retries:
        await asyncio.sleep(10)
        if await attempt_camera_reconnection(camera_id):
            logger.info(f"Camera {camera_id} reconnected")
            await websocket_service.publish_camera_status(camera_id, "online")
            return
        retry_count += 1
    
    # All retries exhausted
    logger.error(f"Camera {camera_id} permanently offline after {max_retries} attempts")
    await mark_camera_offline(camera_id)
    await websocket_service.publish_camera_status(camera_id, "offline")
```

**Model Inference Errors:**
```python
async def safe_model_inference(model: DetectionModel, frame: np.ndarray) -> List[Detection]:
    """Wrap model inference with error handling"""
    try:
        return model.process(frame)
    except Exception as e:
        logger.error(f"Model {model.get_model_name()} inference failed: {e}", exc_info=True)
        return []  # Return empty list, don't block other models
```

**Storage Errors:**
```python
async def persist_with_retry(event: DetectionEvent, max_attempts: int = 3):
    """Persist detection event with exponential backoff retry"""
    for attempt in range(max_attempts):
        try:
            await storage_service.repository.save_detection(event)
            return
        except Exception as e:
            logger.warning(f"Storage attempt {attempt + 1} failed: {e}")
            if attempt < max_attempts - 1:
                await asyncio.sleep(2 ** attempt)
            else:
                logger.error(f"Failed to persist event after {max_attempts} attempts")
                await storage_service.retry_queue.put(event)
```

**WebSocket Errors:**
```python
async def safe_broadcast(connection_manager: ConnectionManager, message: dict):
    """Broadcast with automatic connection cleanup"""
    disconnected = []
    for connection in connection_manager.active_connections:
        try:
            await connection.send_json(message)
        except WebSocketDisconnect:
            logger.info(f"Client disconnected during broadcast")
            disconnected.append(connection)
        except Exception as e:
            logger.error(f"Broadcast error: {e}")
            disconnected.append(connection)
    
    for conn in disconnected:
        await connection_manager.disconnect(conn)
```

### Frontend Error Handling

**WebSocket Reconnection:**
```javascript
class WebSocketClient {
  constructor(url) {
    this.url = url;
    this.ws = null;
    this.reconnectAttempts = 0;
    this.maxReconnectDelay = 30000; // 30 seconds
  }
  
  connect() {
    this.ws = new WebSocket(this.url);
    
    this.ws.onopen = () => {
      console.log('WebSocket connected');
      this.reconnectAttempts = 0;
    };
    
    this.ws.onerror = (error) => {
      console.error('WebSocket error:', error);
    };
    
    this.ws.onclose = () => {
      console.log('WebSocket closed, attempting reconnection...');
      this.reconnect();
    };
  }
  
  reconnect() {
    const delay = Math.min(
      1000 * Math.pow(2, this.reconnectAttempts),
      this.maxReconnectDelay
    );
    
    setTimeout(() => {
      this.reconnectAttempts++;
      this.connect();
    }, delay);
  }
}
```

## Testing Strategy

This system requires a **dual testing approach** combining property-based tests for pure logic and integration/example-based tests for components with external dependencies.

### Property-Based Testing

**Applicable Components:**
- Detection event validation
- Serialization/deserialization logic
- Query filter construction
- CSV export formatting
- Configuration validation
- Model filtering logic
- Confidence threshold logic
- Event aggregation

**Framework:** `hypothesis` (Python) for backend property tests

**Configuration:**
- Minimum 100 iterations per property test
- Custom generators for domain objects (DetectionEvent, BoundingBox, etc.)
- Shrinking enabled for minimal failing examples

**Property Test Tag Format:**
```python
@pytest.mark.property
@pytest.mark.feature("ai-cctv-monitoring-system")
@pytest.mark.validates("Property 5: Detection Event Serialization Round-Trip")
def test_detection_event_serialization_roundtrip():
    """
    For any valid Detection_Event object, serializing to JSON and then 
    deserializing back SHALL produce an equivalent Detection_Event
    """
    pass
```

### Unit Testing

**Focus Areas:**
- Specific error conditions (malformed camera URLs, null detections)
- Edge cases (empty detection lists, zero confidence scores)
- Integration points between components (queue operations, event publishing)
- Mock-based tests for external dependencies (database, WebSocket, camera I/O)

**Example Unit Tests:**
```python
def test_camera_validation_rejects_invalid_url():
    """Verify invalid camera URLs are rejected"""
    invalid_urls = ["", "http://camera", "ftp://camera", "invalid"]
    for url in invalid_urls:
        assert not validate_camera_url(url)

def test_fire_detection_assigns_high_priority():
    """Verify fire detections get high priority"""
    event = create_detection_event(model_name="yolo-fire")
    assert event.priority == "high"

@pytest.mark.asyncio
async def test_model_failure_doesnt_block_other_models(mock_models):
    """Verify one model failure doesn't stop others"""
    engine = DetectionEngine()
    engine.register_model(mock_models['person'])  # Will succeed
    engine.register_model(mock_models['fire'])    # Will fail
    
    results = await engine.process_frame("cam1", test_frame)
    
    # Should have person detection despite fire model failure
    assert len(results) > 0
    assert any(r.model_name == "yolo-person" for r in results)
```

### Integration Testing

**Components Requiring Integration Tests:**
- YOLO model inference (use small test model)
- WebSocket communication (client-server interaction)
- Database queries (use test database)
- Camera capture (mock camera sources)
- End-to-end frame processing pipeline

**Example Integration Tests:**
```python
@pytest.mark.integration
async def test_detection_pipeline_end_to_end():
    """Test complete pipeline from frame capture to storage"""
    # Setup test camera with known frame
    camera = setup_test_camera()
    
    # Process frame through pipeline
    await process_single_frame(camera.source_id)
    
    # Verify detection stored in database
    detections = await storage_service.query_detections(
        camera_id=camera.source_id
    )
    assert len(detections) > 0

@pytest.mark.integration
def test_websocket_broadcast_to_multiple_clients():
    """Verify WebSocket broadcast reaches all clients"""
    clients = [create_test_client() for _ in range(3)]
    
    # Broadcast test message
    event = create_test_detection_event()
    await websocket_service.publish_detection_event(event)
    
    # All clients should receive message
    for client in clients:
        message = client.receive()
        assert message['type'] == 'detection'
        assert message['data']['camera_id'] == event.camera_id
```

### Frontend Testing

**Component Tests (React Testing Library):**
- VideoCanvas rendering and overlay logic
- DetectionHistory filtering and pagination
- WebSocket connection handling
- Error state displays

**Example Frontend Tests:**
```javascript
test('VideoCanvas renders bounding boxes for detections', () => {
  const detections = [
    { bbox: [10, 10, 100, 100], class_name: 'person', confidence: 0.95 }
  ];
  
  render(<VideoCanvas cameraId="cam1" detections={detections} />);
  
  const canvas = screen.getByRole('img');
  // Verify canvas has detection overlay
  expect(canvas).toBeInTheDocument();
});

test('DetectionHistory applies filters correctly', async () => {
  render(<DetectionHistory apiBaseUrl="http://localhost:8000" />);
  
  const modelFilter = screen.getByRole('combobox', { name: /model/i });
  fireEvent.change(modelFilter, { target: { value: 'yolo-fire' } });
  
  await waitFor(() => {
    // Verify API called with correct filter
    expect(mockAxios.get).toHaveBeenCalledWith(
      expect.any(String),
      expect.objectContaining({
        params: expect.objectContaining({ model_name: 'yolo-fire' })
      })
    );
  });
});
```

### Performance Testing

**Metrics to Track:**
- Frame processing latency (target: <500ms per frame)
- Detection event broadcast latency (target: <200ms)
- Database query response time (target: <2s for 7-day queries)
- Frontend frame rate (target: >15 FPS)
- WebSocket connection capacity (target: >100 concurrent clients)

**Performance Test Examples:**
```python
@pytest.mark.performance
async def test_frame_processing_latency():
    """Verify frame processing meets latency requirements"""
    engine = create_detection_engine()
    frame = load_test_frame()
    
    times = []
    for _ in range(100):
        start = time.time()
        await engine.process_frame("test", frame)
        times.append(time.time() - start)
    
    avg_time = sum(times) / len(times)
    p95_time = sorted(times)[95]
    
    assert avg_time < 0.5, f"Average processing time {avg_time}s exceeds 500ms"
    assert p95_time < 0.7, f"P95 processing time {p95_time}s too high"
```

### Test Organization

```
tests/
├── unit/
│   ├── test_detection_validation.py
│   ├── test_serialization.py
│   ├── test_query_filters.py
│   └── test_model_filtering.py
├── property/
│   ├── test_properties_detection.py
│   ├── test_properties_serialization.py
│   ├── test_properties_configuration.py
│   └── generators.py  # Custom hypothesis strategies
├── integration/
│   ├── test_pipeline.py
│   ├── test_websocket.py
│   ├── test_database.py
│   └── test_models.py
├── performance/
│   ├── test_latency.py
│   └── test_throughput.py
└── frontend/
    ├── VideoCanvas.test.jsx
    ├── DetectionHistory.test.jsx
    └── WebSocketClient.test.js
```

### Continuous Testing

**Pre-commit Hooks:**
- Run unit tests and property tests
- Linting (pylint, eslint)
- Type checking (mypy for Python, TypeScript for frontend)

**CI/CD Pipeline:**
1. **Fast Tests** (< 2 minutes): Unit + property tests
2. **Integration Tests** (5-10 minutes): Database, WebSocket, model inference
3. **Performance Tests** (run nightly): Latency and throughput benchmarks
4. **E2E Tests** (run before deployment): Full system with mock cameras

---

## Configuration

### Environment Variables

```bash
# Camera Sources
WEBCAM_ENABLED=true
RTSP_ENABLED=true
DEFAULT_CAMERA_URL=0  # 0 for webcam, rtsp://... for RTSP

# Model Configuration
PERSON_MODEL_PATH=./models/yolov8n.pt
FIRE_MODEL_PATH=./models/fire_detection.pt
CONFIDENCE_THRESHOLD=0.5

# Performance
FRAME_PROCESSING_RATE=5  # FPS
MAX_CONCURRENT_CAMERAS=10
FRAME_QUEUE_SIZE=30

# Storage
DATABASE_URL=postgresql://user:pass@localhost/cctv_db
RETENTION_DAYS=30

# WebSocket
WS_HOST=0.0.0.0
WS_PORT=8000
WS_MAX_CONNECTIONS=100

# Logging
LOG_LEVEL=INFO
LOG_FILE=./logs/cctv_system.log
```

### Example Configuration File

```yaml
# config.yaml
cameras:
  - id: "front_door"
    url: "rtsp://192.168.1.100:554/stream1"
    type: "rtsp"
    enabled: true
  
  - id: "warehouse"
    url: "rtsp://192.168.1.101:554/stream1"
    type: "rtsp"
    enabled: true

models:
  person_detector:
    model_path: "./models/yolov8n.pt"
    confidence_threshold: 0.5
    enabled: true
  
  fire_detector:
    model_path: "./models/fire_yolo.pt"
    confidence_threshold: 0.5
    enabled: true

storage:
  database_url: "postgresql://localhost/cctv"
  retention_days: 30

websocket:
  host: "0.0.0.0"
  port: 8000
  max_connections: 100

performance:
  frame_processing_rate: 5
  max_concurrent_cameras: 10
  frame_queue_size: 30
```

## Deployment Considerations

### Docker Deployment

```dockerfile
# Backend Dockerfile
FROM python:3.10-slim

# Install system dependencies for OpenCV
RUN apt-get update && apt-get install -y \
    libgl1-mesa-glx \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

```dockerfile
# Frontend Dockerfile
FROM node:18-alpine AS builder

WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

COPY . .
RUN npm run build

FROM nginx:alpine
COPY --from=builder /app/build /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
```

### Docker Compose

```yaml
version: '3.8'

services:
  backend:
    build: ./backend
    ports:
      - "8000:8000"
    environment:
      - DATABASE_URL=postgresql://postgres:password@db:5432/cctv
    volumes:
      - ./models:/app/models
      - ./logs:/app/logs
    depends_on:
      - db
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]

  frontend:
    build: ./frontend
    ports:
      - "80:80"
    depends_on:
      - backend

  db:
    image: postgres:15
    environment:
      - POSTGRES_DB=cctv
      - POSTGRES_PASSWORD=password
    volumes:
      - postgres_data:/var/lib/postgresql/data

volumes:
  postgres_data:
```

### Scaling Considerations

**Horizontal Scaling:**
- Backend API servers behind load balancer (Nginx/HAProxy)
- Sticky sessions for WebSocket connections
- Shared Redis for session state
- Distributed task queue (Celery + Redis) for model inference

**Vertical Scaling:**
- GPU memory for multiple concurrent models
- RAM for frame queues (30 frames × cameras × resolution)
- CPU cores for thread pool executors

**Database Optimization:**
- Indexed queries on timestamp, camera_id, model_name
- Partitioning by date for retention policy
- Read replicas for historical queries

---

## Future Enhancements

1. **Additional Detection Models:** Vehicle detection, weapon detection, facial recognition
2. **Alert System:** Email/SMS notifications for high-priority detections
3. **Video Recording:** Save video clips around detection events
4. **Analytics Dashboard:** Detection heatmaps, trend analysis, pattern recognition
5. **Mobile App:** iOS/Android apps for remote monitoring
6. **Model Training Pipeline:** Feedback loop for improving model accuracy
7. **Edge Deployment:** Run inference on edge devices (NVIDIA Jetson, Raspberry Pi)
8. **Multi-tenancy:** Support multiple organizations with isolated data

