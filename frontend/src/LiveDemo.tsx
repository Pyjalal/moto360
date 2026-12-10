import { useEffect, useRef, useState } from 'react'
import { API_BASE, describeError } from './api'
import { PageHeader } from './PageHeader'
import { StatePanel } from './StatePanel'

type DecisionState = 'monitor' | 'caution' | 'conflict' | 'unavailable'

interface DemoTrack {
  track_id: number
  class: string
  position_m: [number, number]
  estimate_m: [number, number] | null
  speed_kmh: number | null
}

interface DemoScenario { id: string; title: string; description: string }

interface DemoState {
  running: boolean
  synthetic: boolean
  scenario: DemoScenario | null
  scenarios: DemoScenario[]
  tracks: DemoTrack[]
  decision: { state: DecisionState; reasons: string[] }
  junction: { conflict_zone: [number, number][]; turning_zone: [number, number][] }
  run?: number
  time_to_conflict_point_s?: number
  lead_time_s?: number | null
  moto_kmh?: number
  decide_ms?: number
  incident_id?: string | null
}

interface Warning { event_id: string; state: string; expires_at: string }

const LABEL: Record<DecisionState, string> = {
  monitor: 'MONITORING',
  caution: 'CAUTION',
  conflict: 'CONFLICT',
  unavailable: 'SYSTEM UNAVAILABLE',
}

// Top-down view window, in metres. The motorcycle travels left to right along y = 10.
const VIEW = { x0: -38, x1: 22, y0: -6, y1: 19 }
const S = 10
const px = (x: number) => (x - VIEW.x0) * S
const py = (y: number) => (VIEW.y1 - y) * S
const poly = (points: [number, number][]) => points.map(([x, y]) => `${px(x)},${py(y)}`).join(' ')

function JunctionView({ state }: { state: DemoState }) {
  const tone = state.decision.state
  return (
    <svg className="junction-view" viewBox={`0 0 ${(VIEW.x1 - VIEW.x0) * S} ${(VIEW.y1 - VIEW.y0) * S}`} role="img" aria-label="Top-down view of the simulated junction">
      <rect x={0} y={0} width="100%" height="100%" className="jv-ground" />
      <rect x={px(VIEW.x0)} y={py(17.5)} width={(VIEW.x1 - VIEW.x0) * S} height={10.5 * S} className="jv-road" />
      <rect x={px(7.5)} y={py(7)} width={5 * S} height={(7 - VIEW.y0) * S} className="jv-road" />
      <line x1={px(VIEW.x0)} y1={py(12.5)} x2={px(VIEW.x1)} y2={py(12.5)} className="jv-lane" />
      <polygon points={poly(state.junction.turning_zone)} className="jv-zone jv-zone-turn" />
      <polygon points={poly(state.junction.conflict_zone)} className={`jv-zone jv-zone-conflict jv-tone-${tone}`} />
      <text x={px(12.6)} y={py(7.6)} className="jv-label">turn pocket</text>
      <text x={px(11.6)} y={py(11.4)} className="jv-label">conflict zone</text>
      <g transform={`translate(${px(13.5)}, ${py(18.6)})`}>
        <rect x={-9} y={-6} width={18} height={12} rx={2} className="jv-camera" />
        <text x={14} y={4} className="jv-label">junction camera</text>
      </g>
      {state.tracks.map((track) => {
        const [x, y] = track.position_m
        const moto = track.class === 'motorcycle'
        const along = moto || Math.abs(y - 15) < 0.5
        const w = (moto ? 2.2 : 4.4) * S
        const h = (moto ? 0.9 : 1.8) * S
        return (
          <g key={track.track_id}>
            {track.estimate_m && <circle cx={px(track.estimate_m[0])} cy={py(track.estimate_m[1])} r={3} className="jv-estimate" />}
            <g transform={`translate(${px(x)}, ${py(y)}) rotate(${along ? 0 : -90})`}>
              <rect x={-w / 2} y={-h / 2} width={w} height={h} rx={moto ? 4 : 5} className={moto ? 'jv-moto' : 'jv-car'} />
            </g>
            <text x={px(x)} y={py(y) - (along ? 16 : 30)} textAnchor="middle" className="jv-tag">
              {moto ? 'motorcycle' : 'car'}{track.speed_kmh !== null ? ` · ${track.speed_kmh.toFixed(0)} km/h` : ''}
            </text>
          </g>
        )
      })}
    </svg>
  )
}

export function LiveDemo() {
  const [state, setState] = useState<DemoState | null>(null)
  const [warning, setWarning] = useState<Warning | null>(null)
  const [backendDown, setBackendDown] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [autoSpeed, setAutoSpeed] = useState(true)
  const [speed, setSpeed] = useState(60)
  const [gap, setGap] = useState(0)
  const failures = useRef(0)

  useEffect(() => {
    let cancelled = false
    const poll = async () => {
      try {
        const [s, w] = await Promise.all([
          fetch(`${API_BASE}/demo/state`, { cache: 'no-store' }),
          fetch(`${API_BASE}/warning/current`, { cache: 'no-store' }),
        ])
        if (!s.ok || !w.ok) throw new Error('bad status')
        const next = (await s.json()) as DemoState
        const current = (await w.json()) as Warning | null
        if (cancelled) return
        failures.current = 0
        setBackendDown(false)
        setState(next)
        setWarning(current)
      } catch {
        failures.current += 1
        if (!cancelled && failures.current >= 5) setBackendDown(true)
      }
    }
    void poll()
    const timer = setInterval(() => void poll(), 100)
    return () => { cancelled = true; clearInterval(timer) }
  }, [])

  const start = async (scenarioId: string) => {
    setError(null)
    try {
      const resp = await fetch(`${API_BASE}/demo/start`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ scenario_id: scenarioId, moto_kmh: autoSpeed ? null : speed, gap_s: gap, loop: true }),
      })
      if (!resp.ok) throw new Error(`Start failed (${resp.status})`)
    } catch (e) {
      setError(describeError(e, 'Could not start the scenario'))
    }
  }

  const stop = async () => {
    setError(null)
    try {
      await fetch(`${API_BASE}/demo/stop`, { method: 'POST' })
    } catch (e) {
      setError(describeError(e, 'Could not stop the scenario'))
    }
  }

  const header = <PageHeader code="Tool · end to end" title="Live Demo" description="Run a simulated encounter through the live engine, warning path and displays." />

  if (backendDown) {
    return <>{header}<StatePanel kind="unavailable" description="The backend is unreachable. No scenario can run and no warnings are active. Retrying automatically." /></>
  }
  if (!state) return <>{header}<StatePanel kind="loading" description="Connecting to the scenario runner." /></>

  const decision = state.decision.state
  const amber = warning !== null
  const value = (v: number | null | undefined, digits: number, unit: string) => (v === null || v === undefined ? '—' : `${v.toFixed(digits)} ${unit}`)

  return (
    <>
      {header}
      <p className="notice notice-caution" role="note">
        <strong>Synthetic scenario.</strong> Simulated vehicles with detection noise; the decision, warning, display ACK and incident come live from the real engine. Not road-safety validation.
      </p>

      <div className="lab-grid">
        <div className="lab-main">
          <section className="panel" aria-label="Junction view">
            <div className="panel-header"><h2>Junction, top-down</h2><span className="state-chip tone-unavailable">Synthetic</span></div>
            <JunctionView state={state} />
            <p className="panel-footnote">Boxes are true positions. Dots are what the tracker estimates from noisy detections, which is what the engine sees.</p>
          </section>
          <section className="panel" aria-label="Scenario controls">
            <div className="panel-header"><h2>Scenario</h2>{state.running && <span className="state-chip tone-monitor">Running · run {state.run}</span>}</div>
            <div className="scenario-buttons">
              {state.scenarios.map((s) => (
                <button key={s.id} className={`btn scenario-btn${state.scenario?.id === s.id ? ' is-active' : ''}`} onClick={() => void start(s.id)}>
                  <span className="scenario-id">{s.id}</span>
                  <span className="scenario-title">{s.title}</span>
                  <span className="scenario-desc">{s.description}</span>
                </button>
              ))}
            </div>
            <div className="scenario-controls">
              <label className="control">
                <span>Motorcycle speed</span>
                <span className="control-row">
                  <input type="checkbox" checked={autoSpeed} onChange={(e) => setAutoSpeed(e.target.checked)} aria-label="Vary speed automatically each run" />
                  <span className="control-hint">vary each run</span>
                  <input type="range" min={30} max={100} step={5} value={speed} disabled={autoSpeed} onChange={(e) => setSpeed(Number(e.target.value))} aria-label="Motorcycle speed in km/h" />
                  <output>{autoSpeed ? '40–75' : speed} km/h</output>
                </span>
              </label>
              <label className="control">
                <span>Car crosses (V02)</span>
                <span className="control-row">
                  <input type="range" min={-1.5} max={1.5} step={0.25} value={gap} onChange={(e) => setGap(Number(e.target.value))} aria-label="Car crossing time relative to the motorcycle, in seconds" />
                  <output>{gap === 0 ? 'same moment' : `${Math.abs(gap).toFixed(2)} s ${gap < 0 ? 'before' : 'after'} the rider`}</output>
                </span>
              </label>
              <button className="btn btn-stop" onClick={() => void stop()} disabled={!state.running}>Stop</button>
            </div>
            <p className="panel-footnote">Change a control, then press a scenario to re-run it with the new values.</p>
            {error && <p className="vision-error" role="alert">{error}</p>}
          </section>
        </div>

        <div className="lab-side">
          <section className={`decision decision-${decision}`} aria-label="Decision">
            <div className="decision-main">
              <p className="decision-eyebrow">Decision</p>
              <p className="decision-state" aria-live="polite">{LABEL[decision]}</p>
            </div>
            <div className="decision-reasons">
              <p className="reasons-title">Reasons</p>
              <ul className="reasons">{state.decision.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
            </div>
          </section>

          <dl className="metric-grid">
            <div className="metric-tile"><dt>To conflict point</dt><dd>{state.running ? value(state.time_to_conflict_point_s, 1, 's') : '—'}</dd></div>
            <div className="metric-tile"><dt>Warning lead time</dt><dd>{value(state.lead_time_s, 1, 's')}</dd></div>
            <div className="metric-tile"><dt>Rider speed</dt><dd>{value(state.moto_kmh, 0, 'km/h')}</dd></div>
            <div className="metric-tile"><dt>Decision time</dt><dd>{value(state.decide_ms, 2, 'ms')}</dd></div>
          </dl>

          <section className="panel" aria-label="What road users see">
            <div className="panel-header"><h2>What road users see</h2></div>
            <div className="mirror-row">
              <div className={`mirror mirror-sign${amber ? ' is-amber' : ''}`}>
                <p className="mirror-caption">Roadside sign (driver)</p>
                <p className="mirror-body">{amber ? 'AWAS MOTOSIKAL' : ''}</p>
              </div>
              <div className={`mirror mirror-helmet${amber ? ' is-amber' : ''}`}>
                <p className="mirror-caption">Helmet display (rider)</p>
                <p className="mirror-body">{amber ? 'AWAS ↑' : ''}</p>
              </div>
            </div>
            <p className="panel-footnote">Both mirror the live warning store. Blank means no current warning; it never means it is clear to go.</p>
            <div className="lab-links">
              <a className="btn btn-small" href="/roadside-display" target="_blank" rel="noreferrer">Open roadside display</a>
              <a className="btn btn-small" href={`${API_BASE}/companion/`} target="_blank" rel="noreferrer">Open helmet companion</a>
              <a className="btn btn-small" href="/connectivity">Delivery log</a>
              <a className="btn btn-small" href="/operator-workflow">Incidents</a>
            </div>
          </section>
        </div>
      </div>
    </>
  )
}
