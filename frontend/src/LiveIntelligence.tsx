import { useEffect, useRef, useState } from 'react'
import { readableReason } from './reasons'
import { PageHeader } from './PageHeader'
import { StatePanel } from './StatePanel'
import { API_BASE, apiWebSocket, describeError } from './api'
import { PlaybackControls } from './PlaybackControls'
import type { PlaybackCommand, PlaybackStatus } from './PlaybackControls'
import { DisplayLauncher, pairedDisplayToken } from './DisplayLauncher'
import { RoadsideDisplay } from './RoadsideDisplay'

interface VisionStatus extends PlaybackStatus {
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
  has_frame?: boolean
  session_id?: string
  segment_id?: number
  frame_sequence?: number | null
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
  const [source, setSource] = useState(() => sessionStorage.getItem('moto360-video-source') ?? '')
  const [cameraId, setCameraId] = useState(() => sessionStorage.getItem('moto360-camera-id') ?? 'CAM 01')
  const [sources, setSources] = useState<{ name: string; source: string }[]>([])
  const [demonstration, setDemonstration] = useState(false)
  const [overlay, setOverlay] = useState(true)
  const [trajectory, setTrajectory] = useState(true)
  const [showDisplay, setShowDisplay] = useState(false)
  const [displayToken, setDisplayToken] = useState(() => pairedDisplayToken('recorded'))
  const [controlBusy, setControlBusy] = useState(false)
  const [streamAttempt, setStreamAttempt] = useState(0)
  const [streamFailed, setStreamFailed] = useState(false)
  const [starting, setStarting] = useState(false)
  const [stopping, setStopping] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const screenRef = useRef<HTMLDivElement>(null)
  const wsRef = useRef<WebSocket | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    fetch(`${API_BASE}/vision/sources`, { signal: controller.signal }).then(async (response) => {
      if (response.ok && !controller.signal.aborted) setSources(await response.json())
    }).catch(() => { /* A local source path still works when the catalogue is unavailable. */ })
    return () => controller.abort()
  }, [])

  useEffect(() => {
    sessionStorage.setItem('moto360-camera-id', cameraId)
    if (!/^rtsps?:/i.test(source)) sessionStorage.setItem('moto360-video-source', source)
  }, [cameraId, source])

  useEffect(() => {
    if (!streamFailed || !backendConnected) return
    const timer = window.setTimeout(() => {
      setStreamAttempt((value) => value + 1)
      setStreamFailed(false)
    }, 1000)
    return () => window.clearTimeout(timer)
  }, [streamFailed, backendConnected])

  useEffect(() => {
    let disposed = false
    let reconnectTimer: number | undefined
    let openTimer: number | undefined
    const wsUrl = apiWebSocket('/ws')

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
        body: JSON.stringify({ source: source.trim(), camera_id: cameraId.trim(),
          demonstration: demonstration && !/^rtsps?:/i.test(source) }),
      })
      if (!resp.ok) {
        const body = await resp.json().catch(() => ({}))
        throw new Error(body.detail || `HTTP ${resp.status}`)
      }
      setStatus(await resp.json())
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

  const controlPlayback = async (request: PlaybackCommand) => {
    setControlBusy(true)
    setError(null)
    try {
      const response = await fetch(`${API_BASE}/vision/playback`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(request),
      })
      const data = await response.json()
      if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : `HTTP ${response.status}`)
      setStatus(data)
    } catch (err) {
      setError(describeError(err, 'Could not change playback'))
    } finally {
      setControlBusy(false)
    }
  }

  const uploadMedia = async (file: File) => {
    setControlBusy(true)
    setError(null)
    try {
      const response = await fetch(`${API_BASE}/vision/upload`, {
        method: 'POST', headers: { 'Content-Type': 'video/mp4' }, body: file,
      })
      const data = await response.json()
      if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : `HTTP ${response.status}`)
      setSource(data.source)
    } catch (err) {
      setError(describeError(err, 'Could not upload the clip'))
    } finally {
      setControlBusy(false)
    }
  }

  // Data is only shown while it is fresh: backend connected and a status received.
  const fresh = backendConnected && hasStatus
  const decision = fresh ? prediction : NO_DECISION
  const unavailable = !fresh || status.state === 'unavailable'
  const decisionTone = toneOf(decision.state)
  const pipelineTone = unavailable ? 'unavailable' : toneOf(status.state)
  const pipelineReasons = fresh && status.reasons.length > 0 ? status.reasons : [NO_PIPELINE_REASON]
  const streamUrl = `${API_BASE}/vision/stream?overlay=${overlay}&trajectory=${trajectory}&session=${status.session_id ?? ''}&segment=${status.segment_id ?? ''}&attempt=${streamAttempt}`

  // Explicit feed state: live, or one of loading / empty / unavailable.
  const feedLive = fresh && (status.has_frame ?? (status.running && status.frame_fresh))
  const feedState = feedLive ? 'live'
    : !backendConnected ? 'unavailable'
    : !hasStatus ? 'waiting'
    : status.playback === 'error' ? 'error'
    : status.playback === 'loading' || (status.running && !status.playback) ? 'starting'
    : status.playback === 'seeking' || status.playback === 'buffering' ? 'buffering'
    : 'empty'

  const feedPanel = (() => {
    switch (feedState) {
      case 'unavailable':
        return <StatePanel kind="unavailable" title="Live feed unavailable" compact description="The backend is not connected. Retrying automatically." />
      case 'waiting':
        return <StatePanel kind="loading" title="Waiting for pipeline status…" compact />
      case 'starting':
        return <StatePanel kind="loading" title="Initialising pipeline…" compact />
      case 'buffering':
        return <StatePanel kind="loading" title={status.playback === 'seeking' ? 'Seeking video…' : 'Waiting for camera frames…'} compact />
      case 'error':
        return <StatePanel kind="error" title="Source unavailable" compact description={status.reasons[0]} />
      default:
        return <StatePanel kind="empty" title="No video source" compact description="Enter a path below and press Start." />
    }
  })()

  const measured = fresh && (status.frame_fresh || status.playback === 'playing')
  const value = (v: number | null | undefined, digits: number) => (measured && v != null ? v.toFixed(digits) : NO_VALUE)
  const displaySource = status.demonstration ? 'recorded' : undefined
  const participants = ['motorcycle', 'vehicle'].flatMap((kind) => {
    const item = decision.inputs[kind] as { track_id?: number; speed?: number } | undefined
    return item?.track_id != null ? [{ kind, id: item.track_id, speed: item.speed }] : []
  })
  const seconds = (input: unknown) => typeof input === 'number' ? `${input.toFixed(2)} s` : NO_VALUE

  return (
    <>
      <PageHeader code="Workspace 01 · M01 + M02" title="Live Intelligence" description="Monitor camera observations and conflict decisions." />
      <div className="playback-actions live-display-bar">
        <button className="btn btn-small" id="show-roadside" aria-expanded={showDisplay}
          onClick={() => setShowDisplay((open) => !open)}>{showDisplay ? 'Hide Roadside Display' : 'Show Roadside Display'}</button>
        <span className="calib-hint">Detect → Map → Measure → Predict → Human response</span>
        {status.demonstration && <strong className="calib-hint">Demonstration playback · paired displays only</strong>}
      </div>
      <div className={showDisplay ? 'camera-split' : undefined}>
      <div className="camera-primary">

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
        <dl className="scene-metrics">
          {participants.map((item) => <div key={item.id}><dt>{item.kind} #{item.id}</dt>
            <dd>{item.speed == null ? NO_VALUE : `${(item.speed * 3.6).toFixed(1)} km/h`}</dd></div>)}
          <div><dt>Time to conflict</dt><dd>{decision.state === 'conflict' ? seconds(decision.inputs.time_to_conflict_s) : NO_VALUE}</dd></div>
          <div><dt>Estimated lead to conflict zone</dt><dd>{seconds(decision.inputs.motorcycle_arrival_conflict_s)}</dd></div>
          {Array.isArray(decision.inputs.conflict_location_m) && <div><dt>Conflict location</dt><dd>{decision.inputs.conflict_location_m.join(', ')} m</dd></div>}
          <div><dt>Warning</dt><dd>{decision.inputs.warning_event_id ? 'Issued' : 'No current delivery evidence'}</dd></div>
        </dl>
        <p className="decision-footnote">
          Dashboard view only. Caution and conflict both show the same amber AWAS MOTOSIKAL on the roadside display. Neither is permission to turn.
        </p>
      </section>

      <div className="live-grid">
        <section className="panel feed-panel" aria-label="Live camera feed">
          <div className="panel-header">
            <h2>Camera feed</h2>
            {fresh && status.playback && <span className="state-chip">{status.playback.toUpperCase()}</span>}
          </div>
          <div className="vision-feed" ref={screenRef}>
            {feedLive && !streamFailed ? (
              <img src={streamUrl} alt={overlay ? 'Live camera feed with detection overlays' : 'Unannotated camera feed'}
                onError={() => setStreamFailed(true)} />
            ) : feedLive ? (
              <StatePanel kind="loading" title="Reconnecting to the frame stream…" compact />
            ) : feedPanel}
          </div>
          {(status.running || status.playback === 'ended') && status.playback && (
            <PlaybackControls status={status} command={(request) => void controlPlayback(request)}
              stop={() => void stopVision()} busy={controlBusy || stopping} overlay={overlay} setOverlay={setOverlay}
              fullscreen={() => { void screenRef.current?.requestFullscreen().catch(() => setError('Fullscreen is unavailable in this browser.')) }} />
          )}
          {(status.running || status.playback === 'ended') && <p className="feed-overlay-label">
            <label><input type="checkbox" checked={trajectory} onChange={(event) => setTrajectory(event.target.checked)} /> Predicted paths</label>
            <span>Solid trails: observed · dashed lines: forecast · amber: conflict zone</span>
          </p>}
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
              {!status.running && status.playback !== 'ended' && (
                <button onClick={startVision} disabled={starting || !source.trim() || !cameraId.trim()} className="btn btn-start">
                  {starting ? 'Starting...' : 'Start'}
                </button>
              )}
            </div>
            {!status.running && status.playback !== 'ended' && (
              <div className="playback-actions">
                {sources.length > 0 && <label>Local footage <select value={sources.some((item) => item.source === source) ? source : ''}
                  onChange={(event) => setSource(event.target.value)}>
                  <option value="">Choose an MP4</option>
                  {sources.map((item) => <option key={item.source} value={item.source}>{item.name}</option>)}
                </select></label>}
                <label>Browse MP4 <input type="file" accept=".mp4,video/mp4" disabled={controlBusy}
                  onChange={(event) => { const file = event.target.files?.[0]; if (file) void uploadMedia(file) }} /></label>
                <label><input type="checkbox" checked={demonstration && !/^rtsps?:/i.test(source)} disabled={/^rtsps?:/i.test(source)}
                  onChange={(event) => setDemonstration(event.target.checked)} /> Demonstration MP4 (loops by default)</label>
              </div>
            )}
            {error && <p className="vision-error" role="alert">{error}</p>}
          </div>
        </section>

        <section className="panel" aria-label="System status">
          <div className="panel-header">
            <h2>Camera pipeline</h2>
            <span className={`state-chip tone-${pipelineTone}`}>{unavailable ? 'SYSTEM UNAVAILABLE' : 'MONITORING'}</span>
          </div>
          <dl className="metric-grid">
            <div className="metric-tile"><dt>Source FPS</dt><dd>{value(status.source_fps, 1)}</dd></div>
            <div className="metric-tile"><dt>Inference throughput (FPS)</dt><dd>{value(status.fps, 1)}</dd></div>
            <div className="metric-tile"><dt>Inference latency</dt><dd>{measured ? `${status.processing_latency_ms.toFixed(0)} ms` : NO_VALUE}</dd></div>
            <div className="metric-tile"><dt>Effective playback</dt><dd>{measured && status.effective_speed != null ? `${status.effective_speed}×` : NO_VALUE}</dd></div>
            <div className="metric-tile"><dt>Active tracks</dt><dd>{value(status.active_tracks, 0)}</dd></div>
            <div className="metric-tile"><dt>Lost tracks</dt><dd>{value(status.lost_tracks, 0)}</dd></div>
            <div className="metric-tile"><dt>Frame fresh</dt><dd>{fresh ? (status.frame_fresh ? 'Yes' : 'No') : NO_VALUE}</dd></div>
            <div className="metric-tile"><dt>Calibration</dt><dd>{decision.inputs.calibrated === true ? 'Configured' : decision.inputs.calibrated === false ? 'Missing' : NO_VALUE}</dd></div>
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
      </div>
      {showDisplay && <section className="panel camera-side-display" aria-label="Roadside Display preview">
        <h2>Roadside Display</h2>
        <RoadsideDisplay key={displaySource ? displayToken ?? 'unpaired' : 'operational'} embedded token={displaySource ? displayToken : undefined} />
        <DisplayLauncher key={displaySource ?? 'operational'} source={displaySource} onPaired={setDisplayToken} />
      </section>}
      </div>
    </>
  )
}
