export interface BoundingBox {
  x1: number
  y1: number
  x2: number
  y2: number
}

export interface Detection {
  bbox: BoundingBox
  confidence: number
  class_name: string
  model_name: string
}

export interface DetectionEvent {
  id: string
  camera_id: string
  model_name: string
  detection: Detection
  timestamp: string
  priority: 'normal' | 'high'
}

export interface CameraStatus {
  camera_id: string
  status: 'online' | 'offline' | 'error'
  message?: string
}
