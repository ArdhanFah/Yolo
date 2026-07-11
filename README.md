# AI CCTV Monitoring System

A real-time video monitoring system with AI-powered object detection using YOLO models.

## Features

- Real-time video streaming from multiple camera sources (webcam and RTSP)
- AI-powered person and fire detection using YOLO models
- WebSocket-based real-time detection event streaming
- Detection history with filtering and CSV export
- Configurable system parameters via YAML configuration
- Docker containerization for easy deployment

## Project Structure

```
Yolo/
├── backend/              # FastAPI backend application
│   ├── app/             # Main application code
│   │   └── main.py
│   ├── config/          # Configuration files
│   │   ├── config.yaml
│   │   ├── .env.example
│   │   └── settings.py
│   ├── models/          # Data models (Pydantic and SQLAlchemy)
│   │   ├── pydantic.py
│   │   └── database.py
│   ├── services/        # Service layer
│   │   └── websocket_manager.py
│   ├── tests/           # Test files
│   ├── requirements.txt
│   ├── Dockerfile
│   └── setup.sh
├── frontend/            # React frontend application
│   ├── src/
│   │   ├── components/  # React components
│   │   │   ├── Dashboard.tsx
│   │   │   ├── VideoCanvas.tsx
│   │   │   └── DetectionHistory.tsx
│   │   ├── services/    # API and WebSocket clients
│   │   │   └── WebSocketClient.ts
│   │   ├── types/       # TypeScript type definitions
│   │   │   └── index.ts
│   │   ├── utils/       # Utility functions
│   │   │   └── index.ts
│   │   ├── App.tsx
│   │   └── main.tsx
│   ├── public/
│   ├── package.json
│   ├── tsconfig.json
│   ├── vite.config.ts
│   ├── Dockerfile
│   └── setup.sh
├── docker-compose.yml   # Docker compose configuration
└── README.md
```

## Quick Start

### Prerequisites

- Python 3.11+
- Node.js 20+
- Docker and Docker Compose (optional)

### Backend Setup

```bash
cd backend
./setup.sh
source venv/bin/activate
uvicorn app.main:app --reload
```

### Frontend Setup

```bash
cd frontend
./setup.sh
npm run dev
```

The frontend will be available at `http://localhost:5173` and the backend API at `http://localhost:8000`.

### Docker Deployment

```bash
# Build and start all services
docker-compose up -d

# View logs
docker-compose logs -f

# Stop services
docker-compose down
```

## Configuration

Configuration is managed through `backend/config/config.yaml` and environment variables.

Key configuration options:

- Camera sources (webcam index or RTSP URLs)
- Detection model paths and confidence thresholds
- Frame processing parameters
- WebSocket connection settings
- Database connection and storage retention

## API Endpoints

- `GET /health` - Health check endpoint
- `GET /api/config` - Get current configuration
- `GET /api/cameras` - List all camera sources
- `GET /api/detections` - Query detection history
- `GET /api/metrics` - Get performance metrics
- `GET /api/config` - Get configuration
- `WebSocket /ws` - Real-time detection events

## Requirements

See `requirements.md` in the `.kiro/specs/ai-cctv-monitoring-system/` directory for detailed requirements.

## License

MIT
