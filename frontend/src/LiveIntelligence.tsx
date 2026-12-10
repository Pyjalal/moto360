import { useEffect, useRef, useState } from 'react'
import { readableReason } from './reasons'
import { PageHeader } from './PageHeader'
import { StatePanel } from './StatePanel'
import { describeError } from './api'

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
  reasons: [],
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
  reasons: [],
  inputs: {},
}

// Until the backend has delivered data, the UI states that fact rather than guessing a cause.
const NO_DECISION: Prediction = { state: 'unavailable', reasons: ['No decision received from the backend'], inputs: {} }
const NO_PIPELINE_REASON = 'No pipeline status received from the backend'

const API_BASE = import.meta.env.DEV ? `${window.location.protocol}//${window.location.hostname}:8000` : ''
const STATUS_POLL_MS = 500
const CONNECT_TIMEOUT_MS = 5000
const RECONNECT_DELAY_MS = 2000

const STATE_LABELS: Record<string, string> = {
  monitor: 'MONITORING',
  caution: 'CAUTION',
  conflict: 'CONFLICT',
  unavailable: 'SYSTEM UNAVAILABLE',
}

const stateLabel = (state: string) => STATE_LABELS[state] ?? state.toUpperCase()

/** Only the four contract states get their own tone; anything unknown fails visible as unavailable. */
const toneOf = (state: string) => (state === 'monitor' || state === 'caution' || state === 'conflict' ? state : 'unavailable')

const NO_VALUE = '—'

export function LiveIntelligence() {
  const [status, setStatus] = useState<VisionStatus>(IDLE_STATUS)
  const [prediction, setPrediction] = useState<Prediction>(IDLE_PREDICTION)
  const [hasStatus, setHasStatus] = useState(false)
  const [backendConnected, setBackendConnected] = useState(false)
  const [source, setSource] = useState('')
  const [cameraId, setCameraId] = useState('CAM 01')
  const [starting, setStarting] = useState(false)
  const [stopping, setStopping] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const imgRef = useRef<HTMLImageElement>(null)
  const wsRef = useRef<WebSocket | null>(null)

  useEffect(() => {
    let disposed = false
    let reconnectTimer: number | undefined
    let openTimer: number | undefined
    const wsUrl = import.meta.env.DEV ? `ws://${window.location.hostname}:8000/ws` : `${window.location.protocol === 'https:' ? 'wss:' : 'ws:'}//${window.location.host}/ws`

    const connect = () => {
      if (disposed) return
      const ws = new WebSocket(wsUrl)
      wsRef.current = ws
      // If the socket never opens, close it so the reconnect loop below retries.
      openTimer = window.setTimeout(() => ws.close(), CONNECT_TIMEOUT_MS)
      ws.onopen = () => {
        window.clearTimeout(openTimer)
        if (!disposed) setBackendConnected(true)
      }
      ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data)
          if (msg.type === 'vision' && msg.status) {
            setStatus(msg.status as VisionStatus)
            setHasStatus(true)
            if (msg.prediction) {
              setPrediction(msg.prediction as Prediction)
            }
          }
        } catch {
          // ignore malformed messages
        }
      }
      ws.onclose = () => {
        window.clearTimeout(openTimer)
        if (disposed) return
        // Drop stale data: nothing is known until the next message arrives.
        setBackendConnected(false)
        setHasStatus(false)
        reconnectTimer = window.setTimeout(connect, RECONNECT_DELAY_MS)
      }
    }
    connect()

    const interval = setInterval(() => {
      const ws = wsRef.current
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send('status')
      }
    }, STATUS_POLL_MS)

    return () => {
      disposed = true
      window.clearTimeout(reconnectTimer)
      window.clearTimeout(openTimer)
      clearInterval(interval)
      wsRef.current?.close()
    }
  }, [])

  const startVision = async () => {
    if (!source.trim() || !cameraId.trim()) return
    setStarting(true)
    setError(null)
    try {
      const resp = await fetch(`${API_BASE}/vision/start`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ source: source.trim(), camera_id: cameraId.trim() }),
      })
      if (!resp.ok) {
        const body = await resp.json().catch(() => ({}))
        throw new Error(body.detail || `HTTP ${resp.status}`)
      }
    } catch (e) {
      setError(describeError(e, 'Failed to start vision pipeline'))
    } finally {
      setStarting(false)
    }
  }

  const stopVision = async () => {
    setStopping(true)
    setError(null)
    try {
      const resp = await fetch(`${API_BASE}/vision/stop`, { method: 'POST' })
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`)
    } catch (e) {
      setError(describeError(e, 'Failed to stop vision pipeline'))
    } finally {
      setStopping(false)
    }
  }

  // Data is only shown while it is fresh: backend connected and a status received.
  const fresh = backendConnected && hasStatus
  const decision = fresh ? prediction : NO_DECISION
  const unavailable = !fresh || status.state === 'unavailable'
  const decisionTone = toneOf(decision.state)
  const pipelineTone = unavailable ? 'unavailable' : toneOf(status.state)
  const pipelineReasons = fresh && status.reasons.length > 0 ? status.reasons : [NO_PIPELINE_REASON]
  const streamUrl = `${API_BASE}/vision/stream`

  // Explicit feed state: live, or one of loading / empty / unavailable.
  const feedLive = fresh && status.running && status.state !== 'unavailable'
  const feedState = feedLive ? 'live'
    : !backendConnected ? 'unavailable'
    : !hasStatus ? 'waiting'
    : status.running ? 'starting'
    : 'empty'

  const feedPanel = (() => {
    switch (feedState) {
      case 'unavailable':
        return <StatePanel kind="unavailable" title="Live feed unavailable" compact description="The backend is not connected. Retrying automatically." />
      case 'waiting':
        return <StatePanel kind="loading" title="Waiting for pipeline status…" compact />
      case 'starting':
        return <StatePanel kind="loading" title="Initialising pipeline…" compact />
      default:
        return <StatePanel kind="empty" title="No video source" compact description="Enter a path below and press Start." />
    }
  })()

  const value = (v: number, digits: number) => (fresh ? v.toFixed(digits) : NO_VALUE)

  return (
    <>
      <PageHeader code="Workspace 01 · M01 + M02" title="Live Intelligence" description="Monitor camera observations and conflict decisions." />

      {typeof prediction.inputs.source === 'string' && prediction.inputs.source.startsWith('synthetic') && (
        <p className="notice notice-caution" role="note">
          <strong>Synthetic source.</strong> This decision is driven by a simulated scenario from the <a href="/live-demo">Live Demo</a>, not by a camera.
        </p>
      )}

      <section className={`decision decision-${decisionTone}`} aria-label="Decision state" id="live-decision">
        <div className="decision-main">
          <p className="decision-eyebrow">Decision</p>
          <p className="decision-state" aria-live="polite">{stateLabel(decision.state)}</p>
        </div>
        <div className="decision-reasons">
          <p className="reasons-title">Reasons</p>
          <ul className="reasons">
            {decision.reasons.length > 0 ? decision.reasons.map((reason, i) => (
              <li key={`${i}-${reason}`}>{readableReason(reason)}</li>
            )) : <li>No reasons reported.</li>}
          </ul>
        </div>
        <p className="decision-footnote">
          Dashboard view only. Caution and conflict both show the same amber AWAS MOTOSIKAL on the roadside display. Neither is permission to turn.
        </p>
      </section>

      <div className="live-grid">
        <section className="panel feed-panel" aria-label="Live camera feed">
          <div className="panel-header">
            <h2>Camera feed</h2>
            {feedLive && <span className="state-chip tone-monitor">Live</span>}
          </div>
          <div className="vision-feed">
            {feedLive ? (
              <img ref={imgRef} src={streamUrl} alt="Live camera feed with detection overlays" />
            ) : feedPanel}
          </div>
          <div className="vision-controls" id="live-camera-controls">
            <label htmlFor="live-camera-id">Camera ID for this source</label>
            <input id="live-camera-id" className="input" value={status.running ? status.camera_id : cameraId}
              disabled={status.running} onChange={(event) => setCameraId(event.target.value)} />
            <label htmlFor="source-input">Video source (MP4 path or RTSP URL)</label>
            <div className="vision-controls-row">
              <input
                id="source-input"
                type="text"
                className="input"
                value={source}
                onChange={(e) => setSource(e.target.value)}
                placeholder="e.g. /path/to/footage.mp4 or rtsp://camera/stream"
                disabled={status.running}
              />
              {status.running ? (
                <button id="stop-vision" onClick={stopVision} disabled={stopping} className="btn btn-stop">Stop</button>
              ) : (
                <button onClick={startVision} disabled={starting || !source.trim() || !cameraId.trim()} className="btn btn-start">
                  {starting ? 'Starting...' : 'Start'}
                </button>
              )}
            </div>
            {error && <p className="vision-error" role="alert">{error}</p>}
          </div>
        </section>

        <section className="panel" aria-label="System status">
          <div className="panel-header">
            <h2>Camera pipeline</h2>
            <span className={`state-chip tone-${pipelineTone}`}>{unavailable ? 'SYSTEM UNAVAILABLE' : 'MONITORING'}</span>
          </div>
          <dl className="metric-grid">
            <div className="metric-tile"><dt>FPS</dt><dd>{value(status.fps, 1)}</dd></div>
            <div className="metric-tile"><dt>Latency</dt><dd>{fresh ? `${status.processing_latency_ms.toFixed(0)} ms` : NO_VALUE}</dd></div>
            <div className="metric-tile"><dt>Active tracks</dt><dd>{value(status.active_tracks, 0)}</dd></div>
            <div className="metric-tile"><dt>Lost tracks</dt><dd>{value(status.lost_tracks, 0)}</dd></div>
            <div className="metric-tile"><dt>Frame fresh</dt><dd>{fresh ? (status.frame_fresh ? 'Yes' : 'No') : NO_VALUE}</dd></div>
          </dl>
          <div className="reasons-block">
            <p className="reasons-title">Pipeline reasons</p>
            <ul className="reasons">
              {pipelineReasons.map((reason, i) => (
                <li key={`${i}-${reason}`}>{reason}</li>
              ))}
            </ul>
          </div>
          <p className="panel-footnote">Camera {status.camera_id} · Source: {fresh && status.source ? status.source : 'unknown'}</p>
        </section>
      </div>
    </>
  )
}
