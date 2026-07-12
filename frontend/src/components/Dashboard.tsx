import React, { useState, useEffect } from 'react'
import VideoCanvas from './VideoCanvas'
import DetectionHistory from './DetectionHistory'
import { WebSocketClient } from '../services/WebSocketClient'
import { DetectionEvent } from '../types'

interface CameraInfo {
  camera_id: string
  source_url: string
  source_type: string
  enabled: boolean
  status: string
}

const Dashboard: React.FC = () => {
  const [cameras, setCameras] = useState<CameraInfo[]>([])
  const [detections, setDetections] = useState<DetectionEvent[]>([])
  const [webSocketClient, setWebSocketClient] = useState<WebSocketClient | null>(null)
  const [connectionStatus, setConnectionStatus] = useState<boolean>(false)

  // Form states for new/editing camera
  const [newCameraId, setNewCameraId] = useState<string>('webcam_0')
  const [newSourceUrl, setNewSourceUrl] = useState<string>('0')
  const [newSourceType, setNewSourceType] = useState<string>('webcam')

  const fetchCameras = () => {
    fetch('/api/cameras')
      .then((res) => {
        if (!res.ok) throw new Error('Failed to fetch cameras')
        return res.json()
      })
      .then((data) => {
        setCameras(data)
      })
      .catch((err) => {
        console.error('Error fetching cameras:', err)
        setCameras([
          {
            camera_id: 'webcam_0',
            source_url: '0',
            source_type: 'webcam',
            enabled: true,
            status: 'offline',
          },
        ])
      })
  }

  useEffect(() => {
    fetchCameras()

    // Fetch initial detection history log
    fetch('/api/detections?limit=50')
      .then((res) => (res.ok ? res.json() : []))
      .then((data) => {
        setDetections(data)
      })
      .catch((err) => console.error('Error fetching detections:', err))

    // Initialize WebSocket connection
    const client = new WebSocketClient()
    setWebSocketClient(client)

    client.onConnection((connected) => {
      setConnectionStatus(connected)
    })

    // Subscribe to detection events with 3-second deduplication to prevent UI flooding
    client.onDetection((event) => {
      setDetections((prev) => {
        const isDuplicate = prev.some(
          (d) =>
            d.camera_id === event.camera_id &&
            d.detection.class_name === event.detection.class_name &&
            Math.abs(new Date(d.timestamp).getTime() - new Date(event.timestamp).getTime()) < 3000
        )
        if (isDuplicate) return prev
        return [event, ...prev].slice(0, 100)
      })
    })

    // Subscribe to camera status updates
    client.onCameraStatus((status) => {
      console.log('Camera status change:', status)
      fetchCameras()
    })

    // Cleanup on unmount
    return () => {
      client.disconnect()
    }
  }, [])

  const handleAddCamera = (e: React.FormEvent) => {
    e.preventDefault()
    if (!newCameraId.trim() || !newSourceUrl.trim()) return

    const configPayload = {
      camera_id: newCameraId.trim(),
      source_url: newSourceUrl.trim(),
      source_type: newSourceType,
      enabled: true,
    }

    fetch('/api/cameras', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(configPayload),
    })
      .then((res) => {
        if (!res.ok) throw new Error('Failed to add camera')
        return res.json()
      })
      .then(() => {
        setNewCameraId(`webcam_${cameras.length}`)
        setNewSourceUrl('0')
        fetchCameras()
      })
      .catch((err) => {
        alert('Error adding camera: ' + err.message)
      })
  }

  const handleDeleteCamera = (cameraId: string) => {
    if (!confirm(`Are you sure you want to remove ${cameraId}?`)) return

    fetch(`/api/cameras/${cameraId}`, {
      method: 'DELETE',
    })
      .then((res) => {
        if (!res.ok) throw new Error('Failed to delete camera')
        return res.json()
      })
      .then(() => {
        fetchCameras()
      })
      .catch((err) => {
        alert('Error deleting camera: ' + err.message)
      })
  }

  // Calculate system alert state (any fire/smoke detected in the last 15 seconds)
  const hasActiveAlert = detections.some(
    (d) =>
      (d.detection.class_name.toLowerCase().includes('fire') ||
        d.detection.class_name.toLowerCase().includes('smoke')) &&
      Math.abs(Date.now() - new Date(d.timestamp).getTime()) < 15000
  )

  return (
    <div className="dashboard-container">
      {/* Header */}
      <header className="dashboard-header">
        <div className="header-brand">
          <div className="brand-icon">
            <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><path d="M23 7a2 2 0 0 0-2.45-1.45L16 7V5a2 2 0 0 0-2-2H2a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2l4.55 1.45A2 2 0 0 0 23 17V7z"/></svg>
          </div>
          <div className="brand-title">
            <h1>AI CCTV Live Monitor</h1>
            <p>Deep Learning Object Detection System</p>
          </div>
        </div>
        <div className="header-status">
          <div className="status-badge">
            <span className={`status-dot ${connectionStatus ? 'online' : 'offline'}`} />
            <span>{connectionStatus ? 'Server Connected' : 'Server Offline'}</span>
          </div>
          <div className="feeds-count">
            <span>{cameras.filter((c) => c.enabled).length}</span> Active Feeds
          </div>
        </div>
      </header>

      {/* Main Workspace */}
      <main className="dashboard-main">
        {/* Left Side: Video workspace */}
        <div className="video-workspace">
          {/* Stats Cards Row */}
          <section className="stats-container">
            <div className="stat-card">
              <div className="stat-icon green">
                <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><path d="M23 7a2 2 0 0 0-2.45-1.45L16 7V5a2 2 0 0 0-2-2H2a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2l4.55 1.45A2 2 0 0 0 23 17V7z"/></svg>
              </div>
              <div className="stat-info">
                <span className="stat-value">{cameras.filter((c) => c.enabled).length}</span>
                <span className="stat-label">Active Cameras</span>
              </div>
            </div>
            <div className="stat-card">
              <div className="stat-icon green">
                <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><line x1="18" y1="20" x2="18" y2="10"></line><line x1="12" y1="20" x2="12" y2="4"></line><line x1="6" y1="20" x2="6" y2="14"></line></svg>
              </div>
              <div className="stat-info">
                <span className="stat-value">{detections.length}</span>
                <span className="stat-label">Total Detections</span>
              </div>
            </div>
            <div className="stat-card">
              <div className={`stat-icon ${hasActiveAlert ? 'rose' : 'green'}`}>
                {hasActiveAlert ? (
                  <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.072-2.143-.224-4.054 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.153.433-2.294 1-3a2.5 2.5 0 0 0 2.5 2.5z"/></svg>
                ) : (
                  <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>
                )}
              </div>
              <div className="stat-info">
                <span
                  className="stat-value"
                  style={{ color: hasActiveAlert ? 'var(--color-rose)' : 'var(--color-emerald)' }}
                >
                  {hasActiveAlert ? 'ALERT ACTIVE' : 'SECURE'}
                </span>
                <span className="stat-label">System Status</span>
              </div>
            </div>
          </section>

          {/* Camera Selection Manager */}
          <section className="camera-manager">
            <div className="manager-title">
              <h3>Camera Device Manager</h3>
              <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Configure Webcams or RTSP Feeds</span>
            </div>

            <form onSubmit={handleAddCamera} className="camera-form">
              <div className="form-group">
                <label htmlFor="cameraId">Camera ID</label>
                <input
                  id="cameraId"
                  type="text"
                  className="form-input"
                  value={newCameraId}
                  onChange={(e) => setNewCameraId(e.target.value)}
                  placeholder="e.g. webcam_0"
                  required
                />
              </div>
              <div className="form-group">
                <label htmlFor="sourceUrl">Source URL / Device ID</label>
                <input
                  id="sourceUrl"
                  type="text"
                  className="form-input"
                  value={newSourceUrl}
                  onChange={(e) => setNewSourceUrl(e.target.value)}
                  placeholder="0 (integrated) or RTSP stream URL"
                  required
                />
              </div>
              <div className="form-group">
                <label htmlFor="sourceType">Source Type</label>
                <select
                  id="sourceType"
                  className="form-input"
                  value={newSourceType}
                  onChange={(e) => setNewSourceType(e.target.value)}
                >
                  <option value="webcam">Integrated Webcam</option>
                  <option value="rtsp">RTSP Stream</option>
                </select>
              </div>
              <button type="submit" className="btn-primary">
                <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><line x1="12" y1="5" x2="12" y2="19"></line><line x1="5" y1="12" x2="19" y2="12"></line></svg> Connect
              </button>
            </form>

            {/* List of active camera configurations */}
            {cameras.length > 0 && (
              <div className="camera-list-mini">
                {cameras.map((cam) => (
                  <div key={cam.camera_id} className="camera-item-mini">
                    <div className="camera-item-info">
                      <span
                        className={`status-dot ${cam.status === 'online' ? 'online' : 'offline'}`}
                        style={{ width: '6px', height: '6px' }}
                      />
                      <span className="name">{cam.camera_id}</span>
                      <span className="source">
                        ({cam.source_type}: {cam.source_url})
                      </span>
                    </div>
                    {cameras.length > 1 && (
                      <button
                        onClick={() => handleDeleteCamera(cam.camera_id)}
                        className="btn-delete"
                        title="Remove camera"
                      >
                        <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><polyline points="3 6 5 6 21 6"></polyline><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path><line x1="10" y1="11" x2="10" y2="17"></line><line x1="14" y1="11" x2="14" y2="17"></line></svg>
                      </button>
                    )}
                  </div>
                ))}
              </div>
            )}
          </section>

          {/* Video Grid */}
          <div className="video-grid">
            {cameras.filter((c) => c.enabled).length === 0 ? (
              <div className="no-detections" style={{ gridColumn: '1 / -1', height: '300px' }}>
                <div className="no-detections-icon" style={{ display: 'flex', justifyContent: 'center', marginBottom: '0.5rem' }}>
                  <svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" style={{ opacity: 0.6 }}><rect x="5" y="2" width="14" height="8" rx="2" ry="2"></rect><line x1="9" y1="22" x2="9" y2="18"></line><line x1="15" y1="22" x2="15" y2="18"></line><path d="M12 18v-8"></path><path d="M17 22H7a2 2 0 0 1-2-2v-2h14v2a2 2 0 0 1-2 2z"></path></svg>
                </div>
                <p>No active camera streams configured. Use the form above to add one.</p>
              </div>
            ) : (
              cameras
                .filter((c) => c.enabled)
                .map((cam) => (
                  <VideoCanvas key={cam.camera_id} cameraId={cam.camera_id} client={webSocketClient} />
                ))
            )}
          </div>
        </div>

        {/* Right Side: Sidebar Live Log */}
        <div className="panel-container">
          <h2 className="panel-title">Live Detections Log</h2>
          <DetectionHistory detections={detections} />
        </div>
      </main>
    </div>
  )
}

export default Dashboard
