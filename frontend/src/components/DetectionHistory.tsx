import React, { useState } from 'react'
import { DetectionEvent } from '../types'

interface DetectionHistoryProps {
  detections: DetectionEvent[]
}

const DetectionHistory: React.FC<DetectionHistoryProps> = ({ detections }) => {
  const [selectedDetection, setSelectedDetection] = useState<DetectionEvent | null>(null)
  const [filterCamera, setFilterCamera] = useState<string>('')
  const [filterType, setFilterType] = useState<string>('')

  const filteredDetections = detections.filter((d) => {
    if (filterCamera && d.cameraId !== filterCamera) return false
    if (filterType && d.detection.className !== filterType) return false
    return true
  })

  return (
    <div className="detection-history">
      <div className="history-filters">
        <select
          value={filterCamera}
          onChange={(e) => setFilterCamera(e.target.value)}
          placeholder="Filter by camera"
        >
          <option value="">All Cameras</option>
          {/* Options will be populated from camera list */}
        </select>

        <select
          value={filterType}
          onChange={(e) => setFilterType(e.target.value)}
          placeholder="Filter by type"
        >
          <option value="">All Types</option>
          <option value="person">Person</option>
          <option value="fire">Fire</option>
        </select>
      </div>

      <div className="detection-list">
        {filteredDetections.length === 0 ? (
          <div className="no-detections">No detections yet</div>
        ) : (
          filteredDetections.map((detection, index) => (
            <div
              key={index}
              className={`detection-item ${selectedDetection?.id === detection.id ? 'selected' : ''}`}
              onClick={() => setSelectedDetection(detection)}
            >
              <div className="detection-header">
                <span className="detection-time">
                  {new Date(detection.timestamp).toLocaleString()}
                </span>
                <span className={`detection-priority ${detection.priority}`}>
                  {detection.priority}
                </span>
              </div>
              <div className="detection-body">
                <span className="detection-camera">{detection.cameraId}</span>
                <span className="detection-type">{detection.detection.className}</span>
                <span className="detection-confidence">
                  {(detection.detection.confidence * 100).toFixed(1)}%
                </span>
              </div>
            </div>
          ))
        )}
      </div>

      {selectedDetection && (
        <div className="detection-detail">
          <h3>Detection Details</h3>
          <p>Timestamp: {new Date(selectedDetection.timestamp).toLocaleString()}</p>
          <p>Camera: {selectedDetection.cameraId}</p>
          <p>Type: {selectedDetection.detection.className}</p>
          <p>Confidence: {(selectedDetection.detection.confidence * 100).toFixed(1)}%</p>
          <p>
            Bounding Box: ({selectedDetection.detection.bbox.x1}, {selectedDetection.detection.bbox.y1}) - (
            {selectedDetection.detection.bbox.x2}, {selectedDetection.detection.bbox.y2})
          </p>
          <button onClick={() => setSelectedDetection(null)}>Close</button>
        </div>
      )}
    </div>
  )
}

export default DetectionHistory
