import React, { useEffect, useRef, useState } from 'react'
import { DetectionEvent } from '../types'
import { WebSocketClient } from '../services/WebSocketClient'

interface VideoCanvasProps {
  cameraId: string
  client: WebSocketClient | null
  width?: number
  height?: number
}

const VideoCanvas: React.FC<VideoCanvasProps> = ({
  cameraId,
  client,
  width = 640,
  height = 480,
}) => {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const [frameRate, setFrameRate] = useState<number>(0)
  const [status, setStatus] = useState<'connected' | 'disconnected' | 'error'>('disconnected')
  const lastFrameTime = useRef<number>(0)
  const frameCount = useRef<number>(0)
  const lastFpsUpdate = useRef<number>(0)

  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas) return

    const ctx = canvas.getContext('2d')
    if (!ctx) return

    // Initialize canvas with black background
    ctx.fillStyle = '#0f172a' // Sleek slate-900 background
    ctx.fillRect(0, 0, width, height)

    // Draw placeholder text
    ctx.fillStyle = '#94a3b8' // Slate-400
    ctx.font = '16px Outfit, sans-serif'
    ctx.textAlign = 'center'
    ctx.fillText('Connecting to camera feed...', width / 2, height / 2)

    setStatus('disconnected')
  }, [cameraId, width, height])

  useEffect(() => {
    if (!client) return

    const canvas = canvasRef.current
    if (!canvas) return
    const ctx = canvas.getContext('2d')
    if (!ctx) return

    const handleFrame = (data: { camera_id: string; frame: string; detections: DetectionEvent[] }) => {
      if (data.camera_id !== cameraId) return

      setStatus('connected')
      const now = Date.now()
      frameCount.current++

      if (now - lastFpsUpdate.current >= 1000) {
        setFrameRate(frameCount.current)
        frameCount.current = 0
        lastFpsUpdate.current = now
      }

      const img = new Image()
      img.onload = () => {
        // Clear canvas and draw frame
        ctx.drawImage(img, 0, 0, width, height)

        // Draw detections
        data.detections.forEach((evt) => {
          const det = evt.detection
          if (!det || !det.bbox) return

          const { x1, y1, x2, y2 } = det.bbox
          
          // Determine scale factor if coordinates are not normalized
          const imgW = img.naturalWidth || width
          const imgH = img.naturalHeight || height
          
          const rx1 = x1 <= 1.0 ? x1 * width : (x1 / imgW) * width
          const ry1 = y1 <= 1.0 ? y1 * height : (y1 / imgH) * height
          const rx2 = x2 <= 1.0 ? x2 * width : (x2 / imgW) * width
          const ry2 = y2 <= 1.0 ? y2 * height : (y2 / imgH) * height
          
          const boxW = rx2 - rx1
          const boxH = ry2 - ry1

          // Select color: vibrant red for fire, bright green for person/others
          const isFire = evt.model_name.toLowerCase().includes('fire') || det.class_name.toLowerCase().includes('fire')
          const color = isFire ? '#ef4444' : '#10b981'

          // Draw bounding box
          ctx.strokeStyle = color
          ctx.lineWidth = 3
          ctx.strokeRect(rx1, ry1, boxW, boxH)

          // Draw label background
          ctx.fillStyle = color
          const label = `${det.class_name} ${(det.confidence * 100).toFixed(0)}%`
          ctx.font = 'bold 12px sans-serif'
          const textWidth = ctx.measureText(label).width
          ctx.fillRect(rx1, Math.max(0, ry1 - 20), textWidth + 10, 20)

          // Draw label text
          ctx.fillStyle = '#ffffff'
          ctx.fillText(label, rx1 + 5, Math.max(14, ry1 - 5))
        })
      }
      img.src = data.frame
    }

    client.onFrame(handleFrame)

    // Listen to camera status changes specifically
    const handleStatus = (statusUpdate: { cameraId: string; status: 'online' | 'offline' | 'error'; message?: string }) => {
      if (statusUpdate.cameraId === cameraId) {
        setStatus(statusUpdate.status === 'online' ? 'connected' : statusUpdate.status === 'offline' ? 'disconnected' : 'error')
      }
    }
    client.onCameraStatus(handleStatus)

  }, [client, cameraId, width, height])

  return (
    <div className="video-card">
      <div className="video-wrapper">
        <canvas
          ref={canvasRef}
          width={width}
          height={height}
          className={`video-canvas ${status !== 'connected' ? 'disconnected' : ''}`}
        />
        <div className="video-overlay-top">
          <span className={`camera-indicator ${status === 'connected' ? 'connected' : status === 'disconnected' ? 'disconnected' : 'error'}`} />
          <span>{cameraId}</span>
        </div>
        {status === 'connected' && (
          <div className="video-overlay-bottom">
            <span>{frameRate} FPS</span>
          </div>
        )}
      </div>
    </div>
  )
}

export default VideoCanvas
