import React, { useEffect, useRef, useState } from 'react'
import { DetectionEvent } from '../types'

interface VideoCanvasProps {
  cameraId: string
  width?: number
  height?: number
}

const VideoCanvas: React.FC<VideoCanvasProps> = ({
  cameraId,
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
    ctx.fillStyle = '#000000'
    ctx.fillRect(0, 0, width, height)

    // Draw placeholder text
    ctx.fillStyle = '#ffffff'
    ctx.font = '16px sans-serif'
    ctx.textAlign = 'center'
    ctx.fillText('Connecting to camera...', width / 2, height / 2)

    setStatus('disconnected')

    return () => {
      // Cleanup if needed
    }
  }, [cameraId, width, height])

  // Update frame rate display
  useEffect(() => {
    const now = Date.now()
    frameCount.current++

    if (now - lastFpsUpdate.current >= 1000) {
      setFrameRate(frameCount.current)
      frameCount.current = 0
      lastFpsUpdate.current = now
    }

    const interval = setInterval(() => {
      // This will be called on each frame update
    }, 1000 / 30) // 30 FPS

    return () => clearInterval(interval)
  }, [])

  return (
    <div className="video-canvas-container">
      <canvas
        ref={canvasRef}
        width={width}
        height={height}
        className={`video-canvas ${status}`}
      />
      <div className="video-canvas-overlay">
        <span className="camera-id">{cameraId}</span>
        <span className="fps-indicator">{frameRate} FPS</span>
        <span className={`status-indicator ${status}`}>
          {status === 'connected' ? '●' : status === 'disconnected' ? '○' : '✖'}
        </span>
      </div>
    </div>
  )
}

export default VideoCanvas
