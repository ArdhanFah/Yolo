import { DetectionEvent, CameraStatus } from '../types'

export class WebSocketClient {
  private ws: WebSocket | null = null
  private url: string
  private reconnectInterval: number = 1000
  private maxReconnectInterval: number = 30000
  private reconnectTimer: number | null = null
  private _isConnected: boolean = false

  // Event listeners
  private onConnectionListeners: ((connected: boolean) => void)[] = []
  private onDetectionListeners: ((event: DetectionEvent) => void)[] = []
  private onCameraStatusListeners: ((status: CameraStatus) => void)[] = []
  private onFrameListeners: ((data: { camera_id: string; frame: string; detections: DetectionEvent[] }) => void)[] = []

  constructor(url: string = 'ws://localhost:8000/ws') {
    this.url = url
    this.connect()
  }

  private connect(): void {
    console.log(`Connecting to WebSocket: ${this.url}`)
    this.ws = new WebSocket(this.url)

    this.ws.onopen = () => {
      console.log('WebSocket connected')
      this._isConnected = true
      this.reconnectInterval = 1000
      this.onConnectionListeners.forEach((listener) => listener(true))
    }

    this.ws.onclose = () => {
      console.log('WebSocket disconnected')
      this._isConnected = false
      this.onConnectionListeners.forEach((listener) => listener(false))
      this.scheduleReconnect()
    }

    this.ws.onerror = (error) => {
      console.error('WebSocket error:', error)
    }

    this.ws.onmessage = (event) => {
      try {
        const message = JSON.parse(event.data)
        this.handleMessage(message)
      } catch (error) {
        console.error('Error parsing WebSocket message:', error)
      }
    }
  }

  private handleMessage(message: any): void {
    switch (message.type) {
      case 'detection':
        this.onDetectionListeners.forEach((listener) => listener(message.data))
        break
      case 'camera_status':
        this.onCameraStatusListeners.forEach((listener) => listener(message.data))
        break
      case 'frame':
        this.onFrameListeners.forEach((listener) => listener(message.data))
        break
      case 'heartbeat':
        // Handle heartbeat if needed
        break
      default:
        console.warn('Unknown message type:', message.type)
    }
  }

  private scheduleReconnect(): void {
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer)
    }

    this.reconnectTimer = window.setTimeout(() => {
      this.connect()
    }, this.reconnectInterval)

    // Exponential backoff with max
    this.reconnectInterval = Math.min(this.reconnectInterval * 2, this.maxReconnectInterval)
  }

  public onConnection(callback: (connected: boolean) => void): void {
    this.onConnectionListeners.push(callback)
  }

  public onDetection(callback: (event: DetectionEvent) => void): void {
    this.onDetectionListeners.push(callback)
  }

  public onCameraStatus(callback: (status: CameraStatus) => void): void {
    this.onCameraStatusListeners.push(callback)
  }

  public onFrame(callback: (data: { camera_id: string; frame: string; detections: DetectionEvent[] }) => void): void {
    this.onFrameListeners.push(callback)
  }

  public send(message: any): void {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(message))
    }
  }

  public disconnect(): void {
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer)
      this.reconnectTimer = null
    }

    if (this.ws) {
      this.ws.close()
      this.ws = null
    }

    this._isConnected = false
  }

  public get isConnected(): boolean {
    return this._isConnected
  }
}
