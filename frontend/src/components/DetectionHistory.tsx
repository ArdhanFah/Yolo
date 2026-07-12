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
    if (filterCamera && d.camera_id !== filterCamera) return false
    if (filterType) {
      const clsName = d.detection.class_name.toLowerCase()
      const filter = filterType.toLowerCase()
      if (filter === 'fire') {
        return clsName.includes('fire')
      }
      if (filter === 'smoke') {
        return clsName.includes('smoke')
      }
      return clsName === filter
    }
    return true
  })

  // Get unique camera list for the dropdown
  const uniqueCameras = Array.from(new Set(detections.map((d) => d.camera_id)))

  return (
    <div className="history-panel">
      {/* Filters Header */}
      <div className="history-filters">
        <select
          value={filterCamera}
          onChange={(e) => setFilterCamera(e.target.value)}
          className="filter-select"
        >
          <option value="">All Cameras</option>
          {uniqueCameras.map((camId) => (
            <option key={camId} value={camId}>{camId}</option>
          ))}
        </select>

        <select
          value={filterType}
          onChange={(e) => setFilterType(e.target.value)}
          className="filter-select"
        >
          <option value="">All Types</option>
          <option value="person">Person</option>
          <option value="fire">Fire</option>
          <option value="smoke">Smoke</option>
        </select>
      </div>

      {/* List Container */}
      <div className="history-list">
        {filteredDetections.length === 0 ? (
          <div className="no-detections">
            <div className="no-detections-icon" style={{ display: 'flex', justifyContent: 'center', marginBottom: '0.5rem' }}>
              <svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" style={{ opacity: 0.6 }}><circle cx="11" cy="11" r="8"></circle><line x1="21" y1="21" x2="16.65" y2="16.65"></line></svg>
            </div>
            <p>No recent detections</p>
          </div>
        ) : (
          filteredDetections.map((detection, index) => {
            const classNameLower = detection.detection.class_name.toLowerCase()
            const isAlert = classNameLower.includes('fire') || classNameLower.includes('smoke')
            const isSelected = selectedDetection?.id === detection.id
            return (
              <div
                key={detection.id || index}
                className={`detection-item ${isSelected ? 'selected' : ''}`}
                onClick={() => setSelectedDetection(detection)}
              >
                <div className="detection-meta">
                  <span className="detection-time">
                    {new Date(detection.timestamp).toLocaleTimeString()}
                  </span>
                  <span className={`priority-badge ${detection.priority || 'normal'}`}>
                    {detection.priority || 'normal'}
                  </span>
                </div>
                <div className="detection-info">
                  <span className="detection-cam">{detection.camera_id}</span>
                  <span className={`detection-label ${isAlert ? 'fire' : 'person'}`} style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                    {isAlert ? (
                      <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.072-2.143-.224-4.054 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.153.433-2.294 1-3a2.5 2.5 0 0 0 2.5 2.5z"/></svg>
                    ) : (
                      <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"></path><circle cx="12" cy="7" r="4"></circle></svg>
                    )}
                    {detection.detection.class_name}
                  </span>
                  <span className="detection-conf">
                    {(detection.detection.confidence * 100).toFixed(0)}%
                  </span>
                </div>
              </div>
            )
          })
        )}
      </div>

      {/* Details Panel */}
      {selectedDetection && (
        <div className="detail-panel">
          <div className="detail-header">
            <h3>Detection Details</h3>
            <button 
              onClick={() => setSelectedDetection(null)}
              className="detail-close"
            >
              Close
            </button>
          </div>
          <div className="detail-grid">
            <div className="detail-field">
              <label>Time</label>
              <span>{new Date(selectedDetection.timestamp).toLocaleTimeString()}</span>
            </div>
            <div className="detail-field">
              <label>Camera</label>
              <span>{selectedDetection.camera_id}</span>
            </div>
            <div className="detail-field">
              <label>Type</label>
              <span className="capitalize">{selectedDetection.detection.class_name}</span>
            </div>
            <div className="detail-field">
              <label>Confidence</label>
              <span>{(selectedDetection.detection.confidence * 100).toFixed(1)}%</span>
            </div>
          </div>
          <div className="detail-bbox">
            BBox: [{selectedDetection.detection.bbox.x1.toFixed(1)}, {selectedDetection.detection.bbox.y1.toFixed(1)}] to [{selectedDetection.detection.bbox.x2.toFixed(1)}, {selectedDetection.detection.bbox.y2.toFixed(1)}]
          </div>
        </div>
      )}
    </div>
  )
}

export default DetectionHistory
