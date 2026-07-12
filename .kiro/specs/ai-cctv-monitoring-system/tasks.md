# Implementation Plan: AI CCTV Monitoring System

## Overview

This implementation plan breaks down the AI CCTV Monitoring System into discrete coding tasks. The system will be built incrementally, starting with core infrastructure (project structure, data models), then backend components (video capture, detection engine, WebSocket service), frontend components (React dashboard, video rendering), and finally integration and testing. Each task builds on previous work, ensuring continuous validation through checkpoints.

The implementation uses Python with FastAPI for the backend, React for the frontend, YOLO models for detection, and PostgreSQL for storage. Tasks are organized to allow parallel execution where possible while maintaining clear dependencies.

## Tasks

- [ ] 1. Set up project structure and core dependencies
  - Create backend directory structure (app/, models/, tests/, config/)
  - Create frontend directory structure (src/components/, src/services/, src/utils/)
  - Initialize Python virtual environment and install core dependencies (FastAPI, OpenCV, Ultralytics YOLO, SQLAlchemy, Pydantic)
  - Initialize React project with TypeScript and install dependencies (axios, websocket client)
  - Create configuration files (config.yaml, .env.example, docker-compose.yml)
  - Set up logging configuration for backend
  - _Requirements: 11.1, 11.2, 11.3_

- [ ] 2. Implement core data models and validation
  - [ ] 2.1 Create Pydantic models for Detection, DetectionEvent, CameraStatus, PerformanceMetrics
    - Define Detection model with bbox, confidence, class_name fields and validation
    - Define DetectionEvent model with camera_id, model_name, detection, timestamp, priority
    - Add JSON encoders for datetime serialization
    - Implement validation for bounding box coordinates (x1 < x2, y1 < y2)
    - Implement validation for confidence scores (0.0 <= confidence <= 1.0)
    - _Requirements: 2.4, 3.4, 2.5, 3.5_

  - [ ]\* 2.2 Write property test for detection event validation
    - **Property 3: Detection Event Validation**
    - **Validates: Requirements 2.5, 3.4**
    - Use hypothesis to generate DetectionEvent objects with various field combinations
    - Verify validation correctly identifies missing fields, null values, invalid types
    - Test edge cases: empty strings, negative coordinates, confidence out of range

  - [ ]\* 2.3 Write property test for detection event serialization round-trip
    - **Property 5: Detection Event Serialization Round-Trip**
    - **Validates: Requirements 5.4, 5.5**
    - Generate random DetectionEvent objects
    - Serialize to JSON, deserialize back, verify equivalence
    - Validate floating-point precision for confidence scores
    - Validate timestamp preservation

  - [ ]\* 2.4 Write property test for fire detection priority assignment
    - **Property 4: Fire Detection Priority Assignment**
    - **Validates: Requirements 3.5**
    - Generate DetectionEvent objects with different model_name values
    - Verify events with model_name="yolo-fire" have priority="high"
    - Verify all other events have priority="normal"

- [ ] 3. Implement database layer and storage service
  - [ ] 3.1 Create SQLAlchemy models and database schema
    - Define DetectionEventModel with all fields matching Pydantic model
    - Define CameraSourceModel for camera configuration
    - Define SystemConfigModel for key-value configuration storage
    - Create database migration scripts (Alembic) with indexes on timestamp, camera_id, model_name
    - Implement database connection pool configuration
    - _Requirements: 6.1, 6.2, 1.1, 1.2, 11.1_

  - [ ] 3.2 Implement DetectionRepository with save and query methods
    - Implement `save_detection()` method with async database insert
    - Implement `query_detections()` method with filters for camera_id, model_name, date range
    - Add pagination support (limit, offset parameters)
    - Implement conversion between SQLAlchemy models and Pydantic domain models
    - _Requirements: 6.1, 6.4, 6.5_

  - [ ]\* 3.3 Write property test for query filter construction
    - **Property 6: Query Filter Construction**
    - **Validates: Requirements 6.4**
    - Generate combinations of optional query parameters (camera_id, model_name, dates)
    - Verify SQL query includes only filters for provided parameters
    - Verify absent parameters don't create null/empty filters

  - [ ] 3.4 Implement StorageService with retry logic
    - Implement `persist_detection()` method with exponential backoff retry
    - Implement retry queue for failed persistence attempts
    - Add error logging for failed storage operations
    - Implement background task to process retry queue
    - _Requirements: 10.3, 6.1_

  - [ ]\* 3.5 Write unit tests for storage service retry logic
    - Mock database failures and verify retry attempts (up to 3 times)
    - Verify exponential backoff delays (1s, 2s, 4s)
    - Verify events added to retry queue after max attempts exceeded
    - _Requirements: 10.3_

- [ ] 4. Implement detection engine and model interfaces
  - [ ] 4.1 Create abstract DetectionModel base class
    - Define abstract methods: `load()`, `process()`, `get_model_name()`
    - Add model_path and confidence_threshold attributes
    - Add is_loaded flag for model state tracking
    - _Requirements: 8.1, 8.2_

  - [ ] 4.2 Implement YOLOPersonDetector
    - Load YOLO model using Ultralytics library in `load()` method
    - Implement `process()` to run inference and filter results by confidence threshold
    - Extract person class detections (class_id == 0) and convert to Detection objects
    - Return list of Detection objects with bounding boxes and confidence scores
    - _Requirements: 2.1, 2.2, 2.3_

  - [ ] 4.3 Implement YOLOFireDetector
    - Load YOLO fire detection model in `load()` method
    - Implement `process()` to run inference and filter by confidence threshold
    - Convert YOLO results to Detection objects
    - _Requirements: 3.1, 3.2, 3.3_

  - [ ]\* 4.4 Write property test for confidence threshold filtering
    - **Property 2: Confidence Threshold Event Creation**
    - **Validates: Requirements 2.3, 3.3**
    - Generate detection results with various confidence scores (0.0 to 1.0)
    - Verify DetectionEvents created only for scores above threshold (default 0.5)
    - Test with different threshold values from configuration

  - [ ] 4.5 Implement DetectionEngine with model registration and execution
    - Implement `register_model()` to add models to registry
    - Implement `enable_model()` and `disable_model()` for runtime control
    - Implement `process_frame()` to run all enabled models in parallel using asyncio thread pool
    - Aggregate detection results from all models
    - Add error handling to prevent one model failure from blocking others
    - _Requirements: 8.3, 8.4, 8.5, 10.1, 12.3_

  - [ ]\* 4.6 Write property test for model execution filtering
    - **Property 8: Model Execution Filtering**
    - **Validates: Requirements 8.5**
    - Register multiple models and enable/disable different combinations
    - Verify only enabled models execute on frames
    - Verify disabled models are skipped

  - [ ]\* 4.7 Write property test for detection event aggregation
    - **Property 10: Detection Event Aggregation**
    - **Validates: Requirements 12.4**
    - Generate detection results from multiple models on same frame
    - Verify aggregation preserves all detections without loss or duplication
    - Verify model_name preserved for each detection

  - [ ]\* 4.8 Write unit tests for model failure isolation
    - Mock one model to raise exception during inference
    - Verify other models continue processing
    - Verify error logged but doesn't propagate
    - _Requirements: 10.1_

- [ ] 5. Implement video stream manager and camera handling
  - [ ] 5.1 Create CameraSource class with frame capture thread
    - Implement `__init__()` with source_id, source_url, source_type
    - Implement `start()` to initialize cv2.VideoCapture and start background thread
    - Implement `_capture_loop()` to continuously read frames into queue
    - Implement `get_frame()` to retrieve latest frame from queue (non-blocking)
    - Implement `stop()` to release resources and stop thread
    - Add frame queue with maxsize=30 to prevent memory overflow
    - _Requirements: 1.1, 1.2, 12.1_

  - [ ]\* 5.2 Write property test for camera URL validation
    - **Property 1: Camera URL Validation**
    - **Validates: Requirements 1.3**
    - Generate various URL formats (integers, rtsp://, http://, invalid strings)
    - Verify validation correctly identifies valid webcam indices and RTSP URLs
    - Verify rejection of invalid formats

  - [ ] 5.3 Implement VideoStreamManager to manage multiple cameras
    - Implement `add_camera()` with connection validation before accepting
    - Implement `remove_camera()` to stop and cleanup camera resources
    - Implement `get_all_frames()` to retrieve latest frames from all active cameras
    - Add error notification when camera connection fails
    - _Requirements: 1.3, 1.4, 1.5, 12.2_

  - [ ]\* 5.4 Write unit tests for camera connection validation
    - Test webcam validation with index 0
    - Test RTSP validation with valid and invalid URLs
    - Verify error logging when connection fails
    - _Requirements: 1.3, 1.4_

  - [ ] 5.5 Implement camera reconnection logic with exponential backoff
    - Add retry counter and max_retries (30 attempts = 5 minutes)
    - Implement 10-second retry interval
    - Mark camera offline after all attempts exhausted
    - Notify frontend via WebSocket when camera status changes
    - _Requirements: 10.2, 10.5_

- [ ] 6. Checkpoint - Core backend components complete
  - Ensure all tests pass for data models, storage, detection engine, and video capture
  - Verify database schema created and migrations applied
  - Verify models can be loaded and perform inference on test images
  - Verify camera sources can be added and frames captured
  - Ask the user if questions arise.

- [ ] 7. Implement WebSocket service for real-time communication
  - [ ] 7.1 Create ConnectionManager class
    - Implement `connect()` to accept new WebSocket connections
    - Implement `disconnect()` to remove closed connections
    - Implement `broadcast()` to send messages to all active connections
    - Implement `send_to_client()` to send to specific client
    - Add asyncio lock for thread-safe connection list management
    - Add automatic cleanup of failed connections during broadcast
    - _Requirements: 5.1, 5.2, 10.4_

  - [ ] 7.2 Implement WebSocketService high-level interface
    - Implement `publish_detection_event()` to broadcast DetectionEvent as JSON
    - Implement `publish_camera_status()` to notify status changes
    - Add message type tagging for frontend routing ("detection", "camera_status")
    - _Requirements: 5.1, 5.4_

  - [ ]\* 7.3 Write unit tests for WebSocket broadcast and error handling
    - Mock WebSocket connections and verify broadcast reaches all clients
    - Verify failed connections removed automatically
    - Verify one client failure doesn't block others
    - _Requirements: 5.1, 10.4_

- [ ] 8. Implement FastAPI endpoints and application setup
  - [ ] 8.1 Create FastAPI application with WebSocket endpoint
    - Initialize FastAPI app with CORS middleware
    - Create WebSocket endpoint `/ws` for real-time updates
    - Implement WebSocket connection handler with ConnectionManager
    - Add heartbeat/ping mechanism to detect disconnected clients
    - _Requirements: 5.1, 5.2_

  - [ ] 8.2 Implement REST API endpoints for camera management
    - POST `/api/cameras` - Add new camera source with validation
    - DELETE `/api/cameras/{camera_id}` - Remove camera source
    - GET `/api/cameras` - List all cameras with status
    - _Requirements: 1.3, 1.4_

  - [ ] 8.3 Implement REST API endpoints for detection history
    - GET `/api/detections` - Query detections with filters (camera_id, model_name, dates, pagination)
    - GET `/api/detections/{id}` - Get single detection by ID
    - Implement query parameter validation using Pydantic models
    - _Requirements: 6.4, 6.5, 7.2_

  - [ ] 8.4 Implement REST API endpoint for performance metrics
    - GET `/api/metrics` - Retrieve current performance metrics per camera
    - Track frame processing times and frame rates
    - _Requirements: 9.1, 9.2, 9.3_

  - [ ] 8.5 Implement REST API endpoint for configuration retrieval
    - GET `/api/config` - Return current configuration values
    - _Requirements: 11.5_

  - [ ]\* 8.6 Write integration tests for API endpoints
    - Test camera CRUD operations with test database
    - Test detection query endpoint with various filter combinations
    - Verify pagination works correctly
    - Test WebSocket connection and message reception
    - _Requirements: 1.3, 6.4, 5.1_

- [ ] 9. Implement video processing pipeline
  - [ ] 9.1 Create background task for frame processing loop
    - Implement main processing loop that retrieves frames from all cameras
    - Dispatch frames to DetectionEngine for inference
    - Collect DetectionEvents from inference results
    - Publish events to WebSocketService and StorageService
    - Track processing time per frame for performance metrics
    - _Requirements: 12.1, 12.2, 12.4, 12.5_

  - [ ] 9.2 Add performance monitoring to processing pipeline
    - Track frame processing time per model
    - Track frame rate per camera
    - Log performance warning when processing exceeds 500ms
    - Store metrics for API endpoint retrieval
    - _Requirements: 9.1, 9.2, 9.4_

  - [ ]\* 9.3 Write integration test for end-to-end pipeline
    - Create test camera with known frame containing detections
    - Run complete pipeline (capture → inference → publish → store)
    - Verify DetectionEvent stored in database
    - Verify event broadcast via WebSocket
    - _Requirements: 12.1, 12.2, 12.3, 12.4, 12.5_

- [ ] 10. Implement configuration management
  - [ ] 10.1 Create configuration loader with validation
    - Implement YAML/environment variable configuration loading
    - Define configuration schema with Pydantic models
    - Validate camera URLs, model paths, thresholds, retention periods
    - _Requirements: 11.1, 11.2, 11.3_

  - [ ]\* 10.2 Write property test for configuration validation
    - **Property 9: Configuration Validation**
    - **Validates: Requirements 11.4**
    - Generate configurations with missing/invalid fields
    - Verify validation rejects invalid configs with specific error messages
    - Test malformed URLs, non-numeric thresholds, invalid file paths

  - [ ] 10.3 Implement configuration validation and startup checks
    - Validate configuration on application startup
    - Log specific validation errors if config invalid
    - Refuse to start if configuration invalid
    - Load default values for optional configuration
    - _Requirements: 11.4_

- [ ] 11. Checkpoint - Backend implementation complete
  - Ensure all backend tests pass (unit, property, integration)
  - Verify API endpoints respond correctly
  - Verify WebSocket connections work and broadcast events
  - Verify frame processing pipeline runs continuously
  - Verify database operations persist and query correctly
  - Ask the user if questions arise.

- [ ] 12. Implement React frontend foundation
  - [ ] 12.1 Create React app structure with TypeScript
    - Set up React project with TypeScript and necessary dependencies
    - Create component directory structure (components/, services/, utils/, types/)
    - Define TypeScript interfaces for DetectionEvent, CameraStatus, Detection
    - Set up Axios HTTP client with base URL configuration
    - _Requirements: 4.1, 7.1_

  - [ ] 12.2 Implement WebSocket client service
    - Create WebSocketClient class with connection management
    - Implement automatic reconnection with exponential backoff (max 30 seconds)
    - Implement message routing based on message type
    - Add event listeners for connection status changes
    - _Requirements: 5.2, 5.3_

  - [ ]\* 12.3 Write unit tests for WebSocket client reconnection
    - Mock WebSocket connection failures
    - Verify exponential backoff delays (1s, 2s, 4s, ... 30s max)
    - Verify reconnection attempts continue until successful
    - _Requirements: 5.3_

- [ ] 13. Implement video canvas renderer component
  - [ ] 13.1 Create VideoCanvas component with canvas rendering
    - Create React component with canvas ref
    - Implement WebSocket connection to receive frames and detection events
    - Implement frame rendering logic with base64 image decoding
    - _Requirements: 4.1, 4.2, 5.1_

  - [ ] 13.2 Add detection overlay rendering to VideoCanvas
    - Implement bounding box drawing on canvas (color-coded by detection type)
    - Render detection labels with class name and confidence score
    - Implement detection event filtering (keep only last 500ms for display)
    - _Requirements: 4.2, 4.3_

  - [ ] 13.3 Add frame rate display and camera status indicator
    - Display current FPS for each camera
    - Show camera connection status (online/offline/error)
    - Update status indicator when camera disconnects
    - _Requirements: 4.4, 4.5, 9.5_

  - [ ]\* 13.4 Write component tests for VideoCanvas
    - Test canvas renders correctly with test frame
    - Test bounding boxes drawn at correct coordinates
    - Test detection labels display correct information
    - Test camera status indicator updates correctly
    - _Requirements: 4.2, 4.3, 4.5_

- [ ] 14. Implement detection history browser component
  - [ ] 14.1 Create DetectionHistory component with filter UI
    - Create form with filters for camera_id, model_name, date range
    - Implement filter state management with React hooks
    - Implement API call to fetch filtered detections
    - _Requirements: 7.1, 7.2_

  - [ ] 14.2 Add paginated detection list display
    - Display detection events in list with 50 items per page
    - Implement pagination controls (previous/next, page number)
    - Show detection metadata (timestamp, camera, type, confidence)
    - _Requirements: 7.3_

  - [ ] 14.3 Add detection detail view and CSV export
    - Implement detail view showing selected detection with frame overlay
    - Implement CSV export functionality for filtered results
    - Format CSV with proper headers and data
    - _Requirements: 7.4, 7.5_

  - [ ]\* 14.4 Write property test for CSV export format
    - **Property 7: CSV Export Format Preservation**
    - **Validates: Requirements 7.5**
    - Generate lists of DetectionEvent objects
    - Export to CSV, verify format validity
    - Parse CSV back and verify field values preserved
    - Test with various detection counts and field values

  - [ ]\* 14.5 Write component tests for DetectionHistory
    - Test filter inputs update correctly
    - Test API called with correct filter parameters
    - Test pagination controls work correctly
    - Test CSV export generates valid file
    - _Requirements: 7.1, 7.2, 7.3, 7.5_

- [ ] 15. Integrate frontend components and create main dashboard
  - [ ] 15.1 Create main Dashboard component with layout
    - Create dashboard layout with video grid and history panel
    - Implement routing for different views (live monitoring, history)
    - Add navigation controls
    - _Requirements: 4.1, 7.1_

  - [ ] 15.2 Integrate VideoCanvas components for all cameras
    - Fetch list of active cameras from backend API
    - Render VideoCanvas component for each camera
    - Handle dynamic camera addition/removal
    - _Requirements: 4.1, 1.5_

  - [ ] 15.3 Integrate DetectionHistory component
    - Add DetectionHistory component to dashboard
    - Connect to backend API for historical queries
    - _Requirements: 7.1, 7.2_

  - [ ]\* 15.4 Write integration tests for dashboard
    - Test dashboard renders all active cameras
    - Test navigation between live and history views
    - Test WebSocket connection established on mount
    - _Requirements: 4.1, 7.1_

- [ ] 16. Checkpoint - Frontend implementation complete
  - Ensure all frontend tests pass (unit, property, component)
  - Verify VideoCanvas displays live video with detection overlays
  - Verify DetectionHistory fetches and displays historical data
  - Verify WebSocket client connects and receives updates
  - Ask the user if questions arise.

- [ ] 17. Create Docker deployment configuration
  - [ ] 17.1 Create backend Dockerfile
    - Set up Python base image with OpenCV dependencies
    - Install Python requirements
    - Configure working directory and startup command (uvicorn)
    - _Requirements: Infrastructure_

  - [ ] 17.2 Create frontend Dockerfile with multi-stage build
    - Use Node.js image for build stage
    - Use Nginx image for production stage
    - Copy built React app to Nginx
    - Configure Nginx for SPA routing
    - _Requirements: Infrastructure_

  - [ ] 17.3 Create docker-compose.yml for complete stack
    - Define services: backend, frontend, database (PostgreSQL)
    - Configure environment variables and volumes
    - Set up network connections between services
    - Add GPU support for backend container (NVIDIA runtime)
    - _Requirements: Infrastructure, 11.1, 11.2_

  - [ ] 17.4 Create database initialization scripts
    - Create SQL scripts for schema creation with indexes
    - Add seed data for testing (sample cameras, configurations)
    - _Requirements: 6.1, 6.2_

- [ ] 18. Implement system initialization and startup
  - [ ] 18.1 Create application startup sequence
    - Load and validate configuration
    - Initialize database connection and run migrations
    - Load YOLO models into memory
    - Register detection models with DetectionEngine
    - Initialize VideoStreamManager with configured cameras
    - Start frame processing background task
    - _Requirements: 11.1, 8.2, 1.3, 12.1_

  - [ ] 18.2 Add health check endpoint
    - Implement GET `/health` endpoint
    - Check database connection, model loading status, camera status
    - Return JSON with component health statuses
    - _Requirements: Infrastructure_

  - [ ]\* 18.3 Write integration test for application startup
    - Test configuration loading with valid and invalid configs
    - Test database initialization
    - Test model loading
    - Verify health check endpoint returns correct status
    - _Requirements: 11.1, 11.4_

- [ ] 19. Add logging and monitoring
  - [ ] 19.1 Configure structured logging
    - Set up Python logging with JSON formatter
    - Add log levels for different component types
    - Log critical events (camera failures, model errors, storage failures)
    - _Requirements: 10.1, 10.2, 10.3, 10.4_

  - [ ] 19.2 Add performance metrics collection
    - Implement metrics tracking for frame processing times
    - Track WebSocket message latency
    - Track database query times
    - Expose metrics via `/api/metrics` endpoint
    - _Requirements: 9.1, 9.2, 9.3, 9.4_

- [ ] 20. Final integration and end-to-end testing
  - [ ]\* 20.1 Write end-to-end tests for complete system
    - Start complete stack with Docker Compose
    - Add test camera sources
    - Verify detections flow from capture → inference → storage → WebSocket → frontend
    - Verify historical queries return correct data
    - Test camera reconnection after simulated failure
    - _Requirements: All_

  - [ ]\* 20.2 Write performance tests
    - Test frame processing latency meets <500ms target
    - Test WebSocket broadcast latency meets <200ms target
    - Test database query response time meets <2s target for 7-day queries
    - Test frontend frame rate achieves >15 FPS
    - _Requirements: 2.2, 3.2, 5.1, 6.5, 4.4_

- [ ] 21. Final checkpoint - Complete system validation
  - Ensure all tests pass (unit, property, integration, E2E, performance)
  - Verify complete system runs with Docker Compose
  - Verify live video displays with detection overlays
  - Verify detection history can be queried and exported
  - Verify system handles camera failures gracefully
  - Verify performance metrics meet requirements
  - Ask the user if questions arise or if ready for deployment.

## Notes

- Tasks marked with `*` are optional testing tasks and can be skipped for faster MVP delivery
- Each implementation task references specific requirements for traceability
- Checkpoints ensure incremental validation and provide opportunities for feedback
- Property tests validate universal correctness properties from the design document
- Unit tests validate specific examples and edge cases
- Integration tests validate component interactions
- The system uses Python (FastAPI, OpenCV, YOLO) for backend and React (TypeScript) for frontend
- GPU support is required for YOLO model inference (configured via Docker NVIDIA runtime)
- Database indexes are critical for query performance (timestamp, camera_id, model_name)
- WebSocket reconnection logic prevents client disconnection from causing data loss
- Error handling ensures one component failure doesn't cascade to others

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["2.1", "3.1", "4.1", "10.1"] },
    {
      "id": 2,
      "tasks": ["2.2", "2.3", "2.4", "3.2", "4.2", "4.3", "10.2", "10.3"]
    },
    { "id": 3, "tasks": ["3.3", "3.4", "4.4", "4.5", "5.1"] },
    { "id": 4, "tasks": ["3.5", "4.6", "4.7", "4.8", "5.2", "5.3"] },
    { "id": 5, "tasks": ["5.4", "5.5", "7.1"] },
    { "id": 6, "tasks": ["7.2", "8.1"] },
    { "id": 7, "tasks": ["7.3", "8.2", "8.3", "8.4", "8.5"] },
    { "id": 8, "tasks": ["8.6", "9.1"] },
    { "id": 9, "tasks": ["9.2", "12.1"] },
    { "id": 10, "tasks": ["9.3", "12.2", "13.1"] },
    { "id": 11, "tasks": ["12.3", "13.2", "14.1"] },
    { "id": 12, "tasks": ["13.3", "14.2"] },
    { "id": 13, "tasks": ["13.4", "14.3", "14.4"] },
    { "id": 14, "tasks": ["14.5", "15.1"] },
    { "id": 15, "tasks": ["15.2", "15.3"] },
    { "id": 16, "tasks": ["15.4", "17.1", "17.2"] },
    { "id": 17, "tasks": ["17.3", "17.4", "18.1"] },
    { "id": 18, "tasks": ["18.2", "19.1"] },
    { "id": 19, "tasks": ["18.3", "19.2"] },
    { "id": 20, "tasks": ["20.1", "20.2"] }
  ]
}
```
