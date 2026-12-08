import { useEffect, useRef, useState } from 'react'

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

const API_BASE = import.meta.env.DEV ? 'http://localhost:8000' : ''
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

export function JunctionStudio() {
  const [config, setConfig] = useState<JunctionConfig>(EMPTY_CONFIG)
  const [calibPoints, setCalibPoints] = useState<CalibPoint[]>([])
  const [metreX, setMetreX] = useState('0')
  const [metreY, setMetreY] = useState('0')
  const [imageUrl, setImageUrl] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [saved, setSaved] = useState(false)
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const imgRef = useRef<HTMLImageElement>(null)

  useEffect(() => {
    drawCanvas()
  }, [calibPoints, config])

  const drawCanvas = () => {
    const canvas = canvasRef.current
    const img = imgRef.current
    if (!canvas || !img) return
    const ctx = canvas.getContext('2d')
    if (!ctx) return
    canvas.width = img.naturalWidth || 640
    canvas.height = img.naturalHeight || 480
    ctx.drawImage(img, 0, 0, canvas.width, canvas.height)
    // Draw calibration points
    calibPoints.forEach((p, i) => {
      ctx.fillStyle = '#26675a'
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
    config.lanes.forEach((z) => drawZone(z, '#5a8'))
    config.approach_paths.forEach((z) => drawZone(z, '#58a'))
    drawZone(config.turning_zone, '#a50')
    drawZone(config.conflict_zone, '#a00')
  }

  const handleCanvasClick = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const canvas = canvasRef.current
    if (!canvas) return
    const rect = canvas.getBoundingClientRect()
    const scaleX = canvas.width / rect.width
    const scaleY = canvas.height / rect.height
    const u = (e.clientX - rect.left) * scaleX
    const v = (e.clientY - rect.top) * scaleY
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
      setError(e instanceof Error ? e.message : 'Calibration failed')
    }
  }

  const loadPreset = async () => {
    setError(null)
    try {
      const resp = await fetch(`${API_BASE}/junction/preset`)
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`)
      const data = await resp.json()
      setConfig(data)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load preset')
    }
  }

  const save = async () => {
    setError(null)
    setSaved(false)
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
      setError(e instanceof Error ? e.message : 'Failed to save')
    }
  }

  return (
    <>
      <p className="eyebrow">Workspace</p>
      <h1>Sites</h1>
      <p>Prepare camera coverage and junction calibration.</p>

      <section className="calib-controls">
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
          <button onClick={calibrate} disabled={calibPoints.length < 4}>Calibrate</button>
          <button onClick={loadPreset}>Load T-junction preset</button>
          <button onClick={() => setCalibPoints([])}>Clear points</button>
          <button onClick={save} className="btn-save">Save junction</button>
        </div>
        {config.calibration && (
          <p className="calib-result">
            Reprojection error: {config.calibration.reprojection_error} m
          </p>
        )}
        {saved && <p className="calib-result">Junction saved.</p>}
        {error && <p className="vision-error">{error}</p>}
      </section>

      <section className="calib-canvas-section">
        <h2>Frame</h2>
        <p className="calib-hint">Start the vision pipeline on the Live Intelligence page, then the latest frame appears here for calibration.</p>
        <div className="calib-canvas-wrapper">
          <img
            ref={imgRef}
            src={imageUrl ?? undefined}
            alt="Calibration frame"
            style={{ display: imageUrl ? 'block' : 'none' }}
            onLoad={() => { setImageUrl(`${API_BASE}/vision/stream`); drawCanvas() }}
          />
          <canvas ref={canvasRef} onClick={handleCanvasClick} />
        </div>
      </section>

      <section className="calib-points-list">
        <h2>Points ({calibPoints.length})</h2>
        <ol>
          {calibPoints.map((p, i) => (
            <li key={i}>
              pixel ({p.pixel_u.toFixed(0)}, {p.pixel_v.toFixed(0)}) → metres ({p.metre_x}, {p.metre_y})
            </li>
          ))}
        </ol>
      </section>

      <section className="notice" aria-label="System status">
        <strong>SYSTEM UNAVAILABLE</strong>
        <p>Calibration and lane zones are not yet linked to the prediction engine.</p>
      </section>
    </>
  )
}
