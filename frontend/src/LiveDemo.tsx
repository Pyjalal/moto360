import { useEffect, useRef, useState } from 'react'
import { API_BASE, apiError, describeError } from './api'
import { DisplayLauncher } from './DisplayLauncher'
import { PageHeader } from './PageHeader'
import { StatePanel } from './StatePanel'
import { readableReason as readable } from './reasons'

type DecisionState = 'monitor' | 'caution' | 'conflict' | 'unavailable'

interface DemoTrack {
  track_id: number
  class: string
  position_m: [number, number]
  estimate_m: [number, number] | null
  speed_kmh: number | null
  velocity_ms?: [number, number] | null
}

interface DemoScenario { id: string; title: string; description: string }
interface DemoEvent { t: number; kind: string; text: string }

interface DemoState {
  running: boolean
  synthetic: boolean
  scenario: DemoScenario | null
  scenarios: DemoScenario[]
  tracks: DemoTrack[]
  decision: { state: DecisionState; reasons: string[] }
  junction: { conflict_zone: [number, number][]; turning_zone: [number, number][] }
  run?: number
  t?: number
  time_to_conflict_point_s?: number
  lead_time_s?: number | null
  moto_kmh?: number
  decide_ms?: number
  incident_id?: string | null
  passed?: boolean
  events?: DemoEvent[]
}

interface Warning { event_id: string; state: string; expires_at: string }
interface Link { recent_count: number; last_rtt_ms: number | null }
interface DemoStartRequest {
  scenario_id: string
  moto_kmh: number | null
  gap_s: number
  loop: boolean
  stop_camera_session_id?: string
}
interface DemoError { message: string; cameraConflict?: boolean; retry?: DemoStartRequest }

const LABEL: Record<DecisionState, string> = {
  monitor: 'MONITORING',
  caution: 'CAUTION',
  conflict: 'CONFLICT',
  unavailable: 'SYSTEM UNAVAILABLE',
}
const SPEEDS: (number | null)[] = [null, 40, 60, 80]

// Top-down window in metres. The motorcycle travels left to right along y = 10.
const VIEW = { x0: -40, x1: 22, y0: -7, y1: 24 }
const S = 16
const W = (VIEW.x1 - VIEW.x0) * S
const H = (VIEW.y1 - VIEW.y0) * S
const px = (x: number) => (x - VIEW.x0) * S
const py = (y: number) => (VIEW.y1 - y) * S
const poly = (points: [number, number][]) => points.map(([x, y]) => `${px(x)},${py(y)}`).join(' ')

function JunctionView({ state, trails }: { state: DemoState; trails: Record<number, [number, number][]> }) {
  const tone = state.decision.state
  return (
    <svg className="junction-view" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Top-down view of the simulated junction">
      <rect width={W} height={H} className="jv-ground" />
      {/* main road, two lanes, and the side road the car turns out of */}
      <rect x={0} y={py(17.5)} width={W} height={10.5 * S} className="jv-road" />
      <rect x={px(7.5)} y={py(7)} width={5 * S} height={(7 - VIEW.y0) * S} className="jv-road" />
      <line x1={0} y1={py(17.5)} x2={W} y2={py(17.5)} className="jv-kerb" />
      <line x1={0} y1={py(7)} x2={px(7.5)} y2={py(7)} className="jv-kerb" />
      <line x1={px(12.5)} y1={py(7)} x2={W} y2={py(7)} className="jv-kerb" />
      <line x1={px(7.5)} y1={py(7)} x2={px(7.5)} y2={H} className="jv-kerb" />
      <line x1={px(12.5)} y1={py(7)} x2={px(12.5)} y2={H} className="jv-kerb" />
      <line x1={0} y1={py(12.5)} x2={W} y2={py(12.5)} className="jv-lane" />
      <line x1={px(7.7)} y1={py(7)} x2={px(12.3)} y2={py(7)} className="jv-stop" />
      <text x={px(-37)} y={py(10) + 5} className="jv-arrow">›››</text>
      <text x={px(19)} y={py(15) + 5} className="jv-arrow">‹‹‹</text>
      <polygon points={poly(state.junction.turning_zone)} className="jv-zone jv-zone-turn" />
      <polygon points={poly(state.junction.conflict_zone)} className={`jv-zone jv-zone-conflict jv-tone-${tone}`} />
      <text x={px(12.9)} y={py(7.7)} className="jv-label">turn pocket</text>
      <text x={px(11.4)} y={py(11.3)} className="jv-label">conflict zone</text>
      {/* the junction camera and its field of view */}
      <polygon points={`${px(14)},${py(19.5)} ${px(-40)},${py(14)} ${px(-40)},${py(4)} ${px(6)},${py(-7)} ${px(17)},${py(-7)}`} className="jv-fov" />
      <g transform={`translate(${px(14)}, ${py(19.5)})`}>
        <rect x={-11} y={-7} width={22} height={14} rx={3} className="jv-camera" />
        <text x={18} y={5} className="jv-label">junction camera</text>
      </g>
      {state.tracks.map((track) => {
        const [x, y] = track.position_m
        const moto = track.class === 'motorcycle'
        const along = moto || Math.abs(y - 15) < 0.5
        const w = (moto ? 2.2 : 4.4) * S
        const h = (moto ? 0.9 : 1.8) * S
        const trail = trails[track.track_id] ?? []
        const v = track.velocity_ms
        const e = track.estimate_m
        return (
          <g key={track.track_id}>
            {trail.length > 1 && <polyline points={poly(trail)} className={moto ? 'jv-trail jv-trail-moto' : 'jv-trail'} />}
            {e && v && state.running && !state.passed && trail.length > 8 && (
              <line x1={px(e[0])} y1={py(e[1])} x2={px(e[0] + v[0] * 3)} y2={py(e[1] + v[1] * 3)} className={`jv-forecast${moto ? ' jv-forecast-moto' : ''}`} />
            )}
            {e && <circle cx={px(e[0])} cy={py(e[1])} r={4} className="jv-estimate" />}
            <g transform={`translate(${px(x)}, ${py(y)}) rotate(${along ? 0 : -90})`}>
              <rect x={-w / 2} y={-h / 2} width={w} height={h} rx={moto ? 6 : 7} className={moto ? 'jv-moto' : 'jv-car'} />
            </g>
            <text x={Math.min(Math.max(px(x), 110), W - 110)} y={along ? py(y) - 20 : py(y) + 56} textAnchor="middle" className="jv-tag">
              {moto ? 'motorcycle' : 'car'}{track.speed_kmh !== null ? ` · ${track.speed_kmh.toFixed(0)} km/h` : ''}
            </text>
          </g>
        )
      })}
    </svg>
  )
}

function Pipeline({ steps }: { steps: { name: string; detail: string; on: boolean; tone?: DecisionState }[] }) {
  return (
    <ol className="pipeline" aria-label="Pipeline status">
      {steps.map((step, i) => (
        <li key={step.name} className={`pipeline-step${step.on ? ' is-on' : ''}${step.tone ? ` tone-${step.tone}` : ''}`}>
          <span className="pipeline-index" aria-hidden="true">{i + 1}</span>
          <span className="pipeline-name">{step.name}</span>
          <span className="pipeline-detail">{step.detail}</span>
        </li>
      ))}
    </ol>
  )
}

export function LiveDemo() {
  const [state, setState] = useState<DemoState | null>(null)
  const [warning, setWarning] = useState<Warning | null>(null)
  const [link, setLink] = useState<Link | null>(null)
  const [backendDown, setBackendDown] = useState(false)
  const [error, setError] = useState<DemoError | null>(null)
  const [starting, setStarting] = useState(false)
  const [speed, setSpeed] = useState<number | null>(null)
  const [gap, setGap] = useState(0)
  const [trails, setTrails] = useState<Record<number, [number, number][]>>({})
  const failures = useRef(0)
  const lastRun = useRef<number | undefined>(undefined)

  useEffect(() => {
    let cancelled = false
    let tick = 0
    const poll = async () => {
      tick += 1
      try {
        const [s, w] = await Promise.all([
          fetch(`${API_BASE}/demo/state`, { cache: 'no-store' }),
          fetch(`${API_BASE}/demo/warning`, { cache: 'no-store' }),
        ])
        if (!s.ok || !w.ok) throw new Error('bad status')
        const next = (await s.json()) as DemoState
        const current = (await w.json()) as Warning | null
        if (cancelled) return
        failures.current = 0
        setBackendDown(false)
        setState(next)
        setWarning(next.running ? current : null)
        setTrails((prev) => {
          if (!next.running) return {}
          const base = next.run === lastRun.current ? prev : {}
          lastRun.current = next.run
          const out: Record<number, [number, number][]> = {}
          for (const track of next.tracks) out[track.track_id] = [...(base[track.track_id] ?? []), track.position_m].slice(-45)
          return out
        })
        if (tick % 10 === 1) {
          const c = await fetch(`${API_BASE}/connectivity/status`, { cache: 'no-store' })
          if (c.ok && !cancelled) setLink((await c.json()) as Link)
        }
      } catch {
        failures.current += 1
        if (!cancelled && failures.current >= 5) setBackendDown(true)
      }
    }
    void poll()
    const timer = setInterval(() => void poll(), 100)
    return () => { cancelled = true; clearInterval(timer) }
  }, [])

  const submitStart = async (request: DemoStartRequest) => {
    setError(null)
    setStarting(true)
    try {
      const resp = await fetch(`${API_BASE}/demo/start`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(request),
      })
      if (resp.status === 409) {
        const detail: unknown = (await resp.json().catch(() => null))?.detail
        if (detail && typeof detail === 'object' && 'message' in detail && typeof detail.message === 'string'
          && 'camera_session_id' in detail && typeof detail.camera_session_id === 'string') {
          setError({ message: detail.message, retry: { ...request, stop_camera_session_id: detail.camera_session_id } })
        } else {
          setError({
            message: typeof detail === 'string' ? detail : 'Stop the camera in Live Intelligence before starting the demo.',
            cameraConflict: true,
          })
        }
      } else if (!resp.ok) {
        throw await apiError(resp, 'Live Demo')
      }
    } catch (e) {
      setError({ message: describeError(e, 'Could not start the scenario') })
    } finally {
      setStarting(false)
    }
  }

  const start = (scenarioId: string, kmh: number | null = speed, gapS: number = gap) =>
    submitStart({ scenario_id: scenarioId, moto_kmh: kmh, gap_s: gapS, loop: true })

  const stop = async () => {
    setError(null)
    try {
      await fetch(`${API_BASE}/demo/stop`, { method: 'POST' })
    } catch (e) {
      setError({ message: describeError(e, 'Could not stop the scenario') })
    }
  }

  const header = <PageHeader code="Tool · end to end" title="Live Demo" description="One simulated encounter, through the real engine, warning path and displays." />

  if (backendDown) {
    return <>{header}<StatePanel kind="unavailable" description="The backend is unreachable. No scenario can run and no warnings are active. Retrying automatically." /></>
  }
  if (!state) return <>{header}<StatePanel kind="loading" description="Connecting to the scenario runner." /></>

  const decision = state.decision.state
  const amber = warning !== null
  const active = state.scenario?.id ?? null
  const retry = error?.retry
  const value = (v: number | null | undefined, digits: number) => (v === null || v === undefined ? '—' : v.toFixed(digits))
  // Changing a control while a scenario runs restarts it with the new values.
  const pickSpeed = (kmh: number | null) => { setSpeed(kmh); if (active) void start(active, kmh, gap) }
  const pickGap = (g: number) => { setGap(g); if (active) void start(active, speed, g) }
  const acked = (link?.recent_count ?? 0) > 0

  return (
    <>
      {header}
      <p className="notice notice-caution demo-notice" role="note">
        <strong>Synthetic scenario.</strong> The vehicles are simulated; everything after them is the real system running live. Not road-safety validation.
      </p>

      <Pipeline steps={[
        { name: 'See', detail: state.running ? `${state.tracks.filter((t) => t.estimate_m).length} tracks` : 'no source', on: state.running },
        { name: 'Predict', detail: state.running ? LABEL[decision].toLowerCase() : 'idle', on: state.running, tone: state.running ? decision : undefined },
        { name: 'Warn', detail: amber ? 'warning live' : 'no warning', on: amber, tone: amber ? 'caution' : undefined },
        { name: 'Confirm', detail: acked && link?.last_rtt_ms != null ? `display ACK ${link.last_rtt_ms.toFixed(0)} ms` : 'open the roadside display', on: acked },
        { name: 'Review', detail: state.incident_id && !state.incident_id.startsWith('not') ? 'incident opened' : 'no incident', on: Boolean(state.incident_id && !state.incident_id.startsWith('not')) },
      ]} />

      <section className={`stage stage-${decision}`} aria-label="Junction view">
        <JunctionView state={state} trails={trails} />
        <div className="stage-decision" aria-live="polite">
          <p className="decision-eyebrow">Decision</p>
          <p className="stage-state">{LABEL[decision]}</p>
        </div>
        <div className="stage-clock">
          <p className="decision-eyebrow">{state.passed ? 'Rider has passed' : 'Rider reaches conflict point in'}</p>
          <p className="stage-count">{state.running && !state.passed ? `${value(state.time_to_conflict_point_s, 1)} s` : '—'}</p>
        </div>
        <p className="stage-legend"><span className="legend-box" /> true position <span className="legend-dot" /> what the tracker estimates <span className="legend-line" /> 3 s forecast <span className="state-chip tone-unavailable">Synthetic</span></p>
      </section>

      <div className="demo-grid">
        <section className="panel" aria-label="Scenario controls">
          <div className="panel-header"><h2>Scenario</h2>{state.running && <span className="state-chip tone-monitor">Run {state.run}</span>}</div>
          <div className="scenario-buttons">
            {state.scenarios.map((s) => (
              <button key={s.id} className={`btn scenario-btn${active === s.id ? ' is-active' : ''}`} disabled={starting} onClick={() => void start(s.id)} title={s.description}>
                <span className="scenario-id">{s.id}</span>
                <span className="scenario-title">{s.title}</span>
              </button>
            ))}
          </div>
          <p className="scenario-desc">{state.scenario?.description ?? 'Pick a scenario to start. It repeats with new speeds until you stop it.'}</p>
          <p className="control-label">Rider speed</p>
          <div className="chip-row" role="group" aria-label="Rider speed">
            {SPEEDS.map((kmh) => (
              <button key={String(kmh)} className={`btn btn-small chip${speed === kmh ? ' is-active' : ''}`} disabled={starting} aria-pressed={speed === kmh} onClick={() => pickSpeed(kmh)}>
                {kmh === null ? 'Varies' : `${kmh} km/h`}
              </button>
            ))}
          </div>
          {active === 'V02' && (
            <>
              <p className="control-label">Car crosses <output>{gap === 0 ? 'at the same moment' : `${Math.abs(gap).toFixed(1)} s ${gap < 0 ? 'before' : 'after'} the rider`}</output></p>
              <input className="gap-slider" type="range" min={-1.5} max={1.5} step={0.5} value={gap} disabled={starting} onChange={(e) => pickGap(Number(e.target.value))} aria-label="Car crossing time relative to the rider, in seconds" />
            </>
          )}
          <button className="btn btn-stop demo-stop" onClick={() => void stop()} disabled={starting || !state.running}>Stop</button>
          {error && <p className="vision-error" role="alert">{error.message}</p>}
          {retry && <button className="btn btn-small" onClick={() => void submitStart(retry)}>
            Stop camera and start scenario
          </button>}
          {error?.cameraConflict && <a href="/">Open Live Intelligence</a>}
        </section>

        <section className="panel" aria-label="Decision detail">
          <div className="panel-header"><h2>Why</h2></div>
          <ul className="reasons">{state.decision.reasons.map((r) => <li key={r}>{readable(r)}</li>)}</ul>
          <dl className="demo-metrics">
            <div><dt>Warning lead time</dt><dd>{value(state.lead_time_s, 1)}{state.lead_time_s != null && ' s'}</dd></div>
            <div><dt>Rider speed</dt><dd>{value(state.moto_kmh, 0)}{state.moto_kmh != null && ' km/h'}</dd></div>
            <div><dt>Decision time</dt><dd>{value(state.decide_ms, 2)}{state.decide_ms != null && ' ms'}</dd></div>
            <div><dt>Deliveries logged</dt><dd>{link ? link.recent_count : '—'}</dd></div>
          </dl>
        </section>

        <section className="panel" aria-label="What road users see">
          <div className="panel-header"><h2>What road users see</h2></div>
          <div className="mirror-row">
            <div className={`mirror mirror-sign${amber ? ' is-amber' : ''}`}>
              <p className="mirror-caption">Roadside sign · driver</p>
              <p className="mirror-body">{amber ? 'AWAS MOTOSIKAL' : ''}</p>
            </div>
            <div className={`mirror mirror-helmet${amber ? ' is-amber' : ''}`}>
              <p className="mirror-caption">Helmet display · rider</p>
              <p className="mirror-body">{amber ? 'AWAS ↑' : ''}</p>
            </div>
          </div>
          <p className="panel-footnote">Blank means no current warning. It never means it is clear to go.</p>
          <ol className="event-log" aria-label="Events in this run">
            {(state.events ?? []).length === 0 && <li className="event-empty">No events yet in this run.</li>}
            {(state.events ?? []).map((ev) => (
              <li key={`${ev.t}-${ev.kind}`} className={`event event-${ev.kind}`}><span className="event-t">{ev.t.toFixed(1)} s</span>{readable(ev.text)}</li>
            ))}
          </ol>
          <div className="lab-links">
            <DisplayLauncher source="synthetic" />
            <a className="btn btn-small" href={`${API_BASE}/companion/`} target="_blank" rel="noreferrer">Operational helmet companion</a>
            <a className="btn btn-small" href="/connectivity">Delivery log</a>
            <a className="btn btn-small" href="/operator-workflow">Incidents</a>
          </div>
        </section>
      </div>
    </>
  )
}
