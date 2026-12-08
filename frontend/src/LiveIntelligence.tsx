import { useEffect, useRef, useState } from 'react'

interface VisionStatus {
  state: string
  reasons: string[]
  fps: number
  processing_latency_ms: number
  frame_fresh: boolean
  active_tracks: number
  lost_tracks: number
  running: boolean
  source: string | null
  camera_id: string
}

const IDLE_STATUS: VisionStatus = {
  state: 'unavailable',
  reasons: ['No video source configured'],
  fps: 0,
  processing_latency_ms: 0,
  frame_fresh: false,
  active_tracks: 0,
  lost_tracks: 0,
  running: false,
  source: null,
  camera_id: 'cam-001',
}

interface Prediction {
  state: string
  reasons: string[]
  inputs: Record<string, unknown>
}

const IDLE_PREDICTION: Prediction = {
  state: 'unavailable',
  reasons: ['No junction configured'],
  inputs: {},
}

const API_BASE = import.meta.env.DEV ? 'http://localhost:8000' : ''

export function LiveIntelligence() {
  const [status, setStatus] = useState<VisionStatus>(IDLE_STATUS)
  const [prediction, setPrediction] = useState<Prediction>(IDLE_PREDICTION)
  const [source, setSource] = useState('')
  const [starting, setStarting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const imgRef = useRef<HTMLImageElement>(null)
  const wsRef = useRef<WebSocket | null>(null)

  useEffect(() => {
    const wsUrl = import.meta.env.DEV ? 'ws://localhost:8000/ws' : `${window.location.protocol === 'https:' ? 'wss:' : 'ws:'}//${window.location.host}/ws`
    const ws = new WebSocket(wsUrl)
    wsRef.current = ws
    const interval = setInterval(() => {
      if (ws.readyState === WebSocket.OPEN) {
        ws.send('status')
      }
    }, 500)
    ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data)
        if (msg.type === 'vision' && msg.status) {
          setStatus(msg.status as VisionStatus)
          if (msg.prediction) {
            setPrediction(msg.prediction as Prediction)
          }
        }
      } catch {
        // ignore malformed messages
      }
    }
    ws.onerror = () => setError('WebSocket connection failed')
    return () => {
      clearInterval(interval)
      ws.close()
    }
  }, [])

  const startVision = async () => {
    if (!source.trim()) return
    setStarting(true)
    setError(null)
    try {
      const resp = await fetch(`${API_BASE}/vision/start`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ source: source.trim() }),
      })
      if (!resp.ok) {
        const body = await resp.json().catch(() => ({}))
        throw new Error(body.detail || `HTTP ${resp.status}`)
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to start vision pipeline')
    } finally {
      setStarting(false)
    }
  }

  const stopVision = async () => {
    setError(null)
    try {
      await fetch(`${API_BASE}/vision/stop`, { method: 'POST' })
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to stop vision pipeline')
    }
  }

  const unavailable = status.state === 'unavailable'
  const streamUrl = `${API_BASE}/vision/stream`

  return (
    <>
      <p className="eyebrow">Workspace</p>
      <h1>Live Intelligence</h1>
      <p>Monitor camera observations and conflict decisions.</p>

      <section className="vision-controls">
        <label htmlFor="source-input">Video source (MP4 path or RTSP URL)</label>
        <input
          id="source-input"
          type="text"
          value={source}
          onChange={(e) => setSource(e.target.value)}
          placeholder="e.g. /path/to/footage.mp4 or rtsp://camera/stream"
          disabled={status.running}
        />
        {status.running ? (
          <button onClick={stopVision} className="btn-stop">Stop</button>
        ) : (
          <button onClick={startVision} disabled={starting || !source.trim()} className="btn-start">
            {starting ? 'Starting...' : 'Start'}
          </button>
        )}
        {error && <p className="vision-error">{error}</p>}
      </section>

      <section className="vision-feed" aria-label="Live camera feed">
        {status.running && !unavailable ? (
          <img ref={imgRef} src={streamUrl} alt="Live camera feed with detection overlays" />
        ) : (
          <div className="vision-placeholder">
            {status.running ? (
              <p>Initialising pipeline...</p>
            ) : (
              <p>No video source. Enter a path above and press Start.</p>
            )}
          </div>
        )}
      </section>

      <section className={`notice ${unavailable ? 'notice-unavailable' : 'notice-monitor'}`} aria-label="System status">
        <strong>{unavailable ? 'SYSTEM UNAVAILABLE' : 'MONITORING'}</strong>
        <ul className="reasons">
          {status.reasons.map((reason, i) => <li key={i}>{reason}</li>)}
        </ul>
        <dl className="metrics">
          <div><dt>FPS</dt><dd>{status.fps.toFixed(1)}</dd></div>
          <div><dt>Latency</dt><dd>{status.processing_latency_ms.toFixed(0)} ms</dd></div>
          <div><dt>Active tracks</dt><dd>{status.active_tracks}</dd></div>
          <div><dt>Lost tracks</dt><dd>{status.lost_tracks}</dd></div>
          <div><dt>Frame fresh</dt><dd>{status.frame_fresh ? 'Yes' : 'No'}</dd></div>
        </dl>
      </section>

      <section className={`notice ${prediction.state === 'unavailable' ? 'notice-unavailable' : prediction.state === 'conflict' ? 'notice-conflict' : prediction.state === 'caution' ? 'notice-caution' : 'notice-monitor'}`} aria-label="Conflict prediction">
        <strong>{prediction.state === 'conflict' ? 'CONFLICT' : prediction.state === 'caution' ? 'CAUTION' : prediction.state === 'unavailable' ? 'SYSTEM UNAVAILABLE' : 'MONITORING'}</strong>
        <ul className="reasons">
          {prediction.reasons.map((reason, i) => <li key={i}>{reason}</li>)}
        </ul>
      </section>
    </>
  )
}
