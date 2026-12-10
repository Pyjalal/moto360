import { useCallback, useEffect, useRef, useState } from 'react'
import { PageHeader } from './PageHeader'
import { StatePanel } from './StatePanel'
import { describeError } from './api'
import { CameraReadiness } from './CameraReadiness'
import type { Coverage, CoveragePoint } from './CameraReadiness'

interface CalibPoint {
  pixel_u: number
  pixel_v: number
  metre_x: number
  metre_y: number
}

interface Zone {
  name: string
  polygon_px: number[][]
  polygon_metres?: number[][]
}

interface JunctionConfig {
  junction_id: string
  camera_id: string
  traffic_rule: string
  calibration: { homography: number[]; reprojection_error: number } | null
  lanes: Zone[]
  approach_paths: Zone[]
  turning_zone: Zone | null
  conflict_zone: Zone | null
}

const API_BASE = import.meta.env.DEV ? `${window.location.protocol}//${window.location.hostname}:8000` : ''
const FRAME_TIMEOUT_MS = 8000
const EMPTY_CONFIG: JunctionConfig = {
  junction_id: 'MY-001',
  camera_id: 'CAM 01',
  traffic_rule: 'left-hand',
  calibration: null,
  lanes: [],
  approach_paths: [],
  turning_zone: null,
  conflict_zone: null,
}

// Zone outline colours on the calibration frame. Deliberately no green.
const ZONE_COLOURS = { lane: '#4f9be8', approach: '#9b8cf0', turning: '#f0a030', conflict: '#ff4d4d', point: '#ffb84d' }

type FrameState = 'loading' | 'live' | 'unavailable'
type BusyAction = 'calibrate' | 'preset' | 'save' | null

export function JunctionStudio() {
  const [config, setConfig] = useState<JunctionConfig>(EMPTY_CONFIG)
  const [calibPoints, setCalibPoints] = useState<CalibPoint[]>([])
  const [metreX, setMetreX] = useState('0')
  const [metreY, setMetreY] = useState('0')
  const [frameState, setFrameState] = useState<FrameState>('loading')
  const [frameUrl, setFrameUrl] = useState<string | null>(null)
  const [frameSize, setFrameSize] = useState<{ width: number; height: number } | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [saved, setSaved] = useState(false)
  const [busy, setBusy] = useState<BusyAction>(null)
  const [coverage, setCoverage] = useState<Coverage>({ entry: ['', ''], conflict: ['', ''] })
  const [picking, pick] = useState<CoveragePoint | null>(null)
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const imgRef = useRef<HTMLImageElement>(null)
  const frameTimerRef = useRef<number | undefined>(undefined)

  const drawCanvas = () => {
    const canvas = canvasRef.current
    const img = imgRef.current
    if (!canvas || !img || !img.naturalWidth) return
    const ctx = canvas.getContext('2d')
    if (!ctx) return
    canvas.width = img.naturalWidth
    canvas.height = img.naturalHeight
    ctx.drawImage(img, 0, 0, canvas.width, canvas.height)
    // Draw calibration points
    calibPoints.forEach((p, i) => {
      ctx.fillStyle = ZONE_COLOURS.point
      ctx.beginPath()
      ctx.arc(p.pixel_u, p.pixel_v, 5, 0, Math.PI * 2)
      ctx.fill()
      ctx.fillStyle = '#fff'
      ctx.font = '12px system-ui'
      ctx.fillText(`${i + 1}`, p.pixel_u + 8, p.pixel_v - 8)
    })
    // Draw zones
    const drawZone = (zone: Zone | null, colour: string) => {
      if (!zone || zone.polygon_px.length < 2) return
      ctx.strokeStyle = colour
      ctx.lineWidth = 2
      ctx.beginPath()
      zone.polygon_px.forEach(([x, y], i) => {
        if (i === 0) ctx.moveTo(x, y)
        else ctx.lineTo(x, y)
      })
      ctx.closePath()
      ctx.stroke()
    }
    config.lanes.forEach((z) => drawZone(z, ZONE_COLOURS.lane))
    config.approach_paths.forEach((z) => drawZone(z, ZONE_COLOURS.approach))
    drawZone(config.turning_zone, ZONE_COLOURS.turning)
    drawZone(config.conflict_zone, ZONE_COLOURS.conflict)
    if ([...coverage.entry, ...coverage.conflict].every((value) => value !== '')) {
      ctx.strokeStyle = ZONE_COLOURS.point
      ctx.lineWidth = 3
      ctx.beginPath()
      ctx.moveTo(Number(coverage.entry[0]), Number(coverage.entry[1]))
      ctx.lineTo(Number(coverage.conflict[0]), Number(coverage.conflict[1]))
      ctx.stroke()
    }
  }

  useEffect(() => {
    drawCanvas()
  }, [calibPoints, config, coverage])

  // The canvas overlay only mounts once a frame is live, so redraw as soon as it appears.
  useEffect(() => {
    if (frameState === 'live') drawCanvas()
  }, [frameState])

  // Request the latest frame from the vision pipeline once on load; "Refresh frame" repeats it.
  const requestFrame = useCallback(() => {
    window.clearTimeout(frameTimerRef.current)
    setFrameState('loading')
    setFrameUrl(`${API_BASE}/vision/stream?t=${Date.now()}`)
    frameTimerRef.current = window.setTimeout(() => setFrameState('unavailable'), FRAME_TIMEOUT_MS)
  }, [])

  useEffect(() => {
    requestFrame()
    return () => window.clearTimeout(frameTimerRef.current)
  }, [requestFrame])

  const handleCanvasClick = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const canvas = canvasRef.current
    if (!canvas) return
    const rect = canvas.getBoundingClientRect()
    const scaleX = canvas.width / rect.width
    const scaleY = canvas.height / rect.height
    const u = (e.clientX - rect.left) * scaleX
    const v = (e.clientY - rect.top) * scaleY
    if (picking) {
      setCoverage({ ...coverage, [picking]: [u.toFixed(1), v.toFixed(1)] })
      pick(null)
      return
    }
    const x = parseFloat(metreX) || 0
    const y = parseFloat(metreY) || 0
    setCalibPoints([...calibPoints, { pixel_u: u, pixel_v: v, metre_x: x, metre_y: y }])
  }

  const calibrate = async () => {
    if (calibPoints.length < 4) {
      setError('At least 4 calibration points are required')
      return
    }
    setError(null)
    setBusy('calibrate')
    try {
      const resp = await fetch(`${API_BASE}/junction/calibrate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ points: calibPoints }),
      })
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`)
      const data = await resp.json()
      setConfig({ ...config, calibration: data })
    } catch (e) {
      setError(describeError(e, 'Calibration failed'))
    } finally {
      setBusy(null)
    }
  }

  const loadPreset = async () => {
    setError(null)
    setBusy('preset')
    try {
      const resp = await fetch(`${API_BASE}/junction/preset`)
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`)
      const data = await resp.json()
      setConfig(data)
    } catch (e) {
      setError(describeError(e, 'Failed to load preset'))
    } finally {
      setBusy(null)
    }
  }

  const save = async () => {
    setError(null)
    setSaved(false)
    setBusy('save')
    try {
      const body = {
        junction_id: config.junction_id,
        camera_id: config.camera_id,
        traffic_rule: config.traffic_rule,
        calibration: calibPoints.length >= 4 ? { points: calibPoints } : null,
        lanes: config.lanes,
        approach_paths: config.approach_paths,
        turning_zone: config.turning_zone,
        conflict_zone: config.conflict_zone,
      }
      const resp = await fetch(`${API_BASE}/junction/save`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      })
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`)
      const data = await resp.json()
      setConfig(data)
      setSaved(true)
    } catch (e) {
      setError(describeError(e, 'Failed to save'))
    } finally {
      setBusy(null)
    }
  }

  const frameHint = 'Start the vision pipeline on the Live Intelligence page, then refresh to load the latest frame for calibration.'

  return (
    <>
      <PageHeader code="Workspace 02 · M03" title="Sites" description="Prepare camera coverage and junction calibration." />

      <section className="panel calib-controls" aria-label="Calibration">
        <h2>Calibration</h2>
        <div className="calib-row">
          <label>Junction ID <input value={config.junction_id} onChange={(e) => setConfig({ ...config, junction_id: e.target.value })} /></label>
          <label>Camera ID <input value={config.camera_id} onChange={(e) => setConfig({ ...config, camera_id: e.target.value })} /></label>
        </div>
        <div className="calib-row">
          <label>Metre X <input type="number" value={metreX} onChange={(e) => setMetreX(e.target.value)} /></label>
          <label>Metre Y <input type="number" value={metreY} onChange={(e) => setMetreY(e.target.value)} /></label>
          <span className="calib-hint">Click on the frame to place a point at the entered metres.</span>
        </div>
        <div className="calib-buttons">
          <button className="btn" onClick={calibrate} disabled={calibPoints.length < 4 || busy !== null}>
            {busy === 'calibrate' ? 'Calibrating...' : 'Calibrate'}
          </button>
          <button className="btn" onClick={loadPreset} disabled={busy !== null}>
            {busy === 'preset' ? 'Loading...' : 'Load T-junction preset'}
          </button>
          <button className="btn" onClick={() => setCalibPoints([])} disabled={calibPoints.length === 0}>Clear points</button>
          <button onClick={save} disabled={busy !== null} className="btn btn-save">
            {busy === 'save' ? 'Saving...' : 'Save junction'}
          </button>
        </div>
        {config.calibration && (
          <p className="calib-result">Reprojection error: {config.calibration.reprojection_error} m</p>
        )}
        {saved && <p className="calib-result">Junction saved.</p>}
        {error && <p className="vision-error" role="alert">{error}</p>}
      </section>

      <section className="panel calib-canvas-section" aria-label="Calibration frame">
        <div className="panel-header">
          <h2>Frame</h2>
          <button className="btn btn-small" onClick={requestFrame} disabled={frameState === 'loading'}>
            {frameState === 'loading' ? 'Loading frame...' : 'Refresh frame'}
          </button>
        </div>
        <div
          className={`calib-canvas-wrapper${frameState === 'live' ? ' has-frame' : ''}`}
          style={frameSize ? { aspectRatio: `${frameSize.width} / ${frameSize.height}` } : undefined}
        >
          <img
            ref={imgRef}
            className={frameState === 'live' ? undefined : 'is-hidden'}
            src={frameUrl ?? undefined}
            alt="Calibration frame"
            onLoad={() => {
              const img = imgRef.current
              window.clearTimeout(frameTimerRef.current)
              setFrameState('live')
              if (img) setFrameSize({ width: img.naturalWidth, height: img.naturalHeight })
              drawCanvas()
            }}
            onError={() => {
              window.clearTimeout(frameTimerRef.current)
              setFrameState('unavailable')
              setFrameSize(null)
            }}
          />
          {frameState === 'live' && <canvas ref={canvasRef} onClick={handleCanvasClick} aria-label="Calibration frame overlay" />}
          {frameState === 'loading' && <StatePanel kind="loading" title="Loading latest frame…" compact description={frameHint} />}
          {frameState === 'unavailable' && (
            <StatePanel kind="unavailable" title="Frame unavailable" compact description={`${frameHint} The vision pipeline returned no frame.`} action={<button className="btn btn-small" onClick={requestFrame}>Retry</button>} />
          )}
        </div>
        <p className="calib-hint" role={picking ? 'status' : undefined}>{picking ? `Select the ${picking} point on the frame.` : frameHint}</p>
      </section>

      <section className="panel calib-points-list" aria-label="Calibration points">
        <h2>Points ({calibPoints.length})</h2>
        {calibPoints.length === 0 ? (
          <StatePanel kind="empty" title="No calibration points yet" compact description="At least 4 points are needed. Click on the frame to place the first one." />
        ) : (
          <ol>
            {calibPoints.map((p, i) => (
              <li key={i}>
                pixel ({p.pixel_u.toFixed(0)}, {p.pixel_v.toFixed(0)}) → metres ({p.metre_x}, {p.metre_y})
              </li>
            ))}
          </ol>
        )}
      </section>

      <CameraReadiness key={`${config.junction_id}/${config.camera_id}/${JSON.stringify(config.calibration)}`}
        junctionId={config.junction_id} cameraId={config.camera_id} coverage={coverage}
        setCoverage={setCoverage} frameReady={frameState === 'live'} picking={picking} pick={pick} />

      <section className="notice notice-unavailable" aria-label="System status">
        <strong>SYSTEM UNAVAILABLE</strong>
        <p>Check operational prediction status in Live Intelligence.</p>
      </section>
    </>
  )
}
