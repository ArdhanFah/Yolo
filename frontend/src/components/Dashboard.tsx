import React, { useState, useEffect } from 'react'
import VideoCanvas from './VideoCanvas'
import DetectionHistory from './DetectionHistory'
import { WebSocketClient } from '../services/WebSocketClient'
import { DetectionEvent } from '../types'

const Dashboard: React.FC = () => {
  const [cameras, setCameras] = useState<string[]>([])
  const [detections, setDetections] = useState<DetectionEvent[]>([])
  const [webSocketClient, setWebSocketClient] = useState<WebSocketClient | null>(null)

  useEffect(() => {
    // Initialize WebSocket connection
    const client = new WebSocketClient()
    setWebSocketClient(client)

    // Subscribe to detection events
    client.onDetection((event) => {
      setDetections((prev) => [event, ...prev].slice(0, 100))
    })

    // Subscribe to camera status updates
    client.onCameraStatus((status) => {
      console.log('Camera status:', status)
    })

    // Cleanup on unmount
    return () => {
      client.disconnect()
    }
  }, [])

  return (
    <div className="dashboard">
      <header className="dashboard-header">
        <h1>AI CCTV Monitoring System</h1>
        <div className="camera-count">{cameras.length} Cameras Active</div>
      </header>

      <main className="dashboard-main">
        <div className="video-grid">
          {cameras.map((cameraId) => (
            <VideoCanvas key={cameraId} cameraId={cameraId} />
          ))}
        </div>

        <aside className="detection-panel">
          <h2>Detection History</h2>
          <DetectionHistory detections={detections} />
        </aside>
      </main>
    </div>
  )
}

export default Dashboard
