import { useEffect, useState } from 'react'
import { API_BASE } from './api'
import { PageHeader } from './PageHeader'
import { StatePanel } from './StatePanel'

interface Summary {
  accuracy: null | {
    encounters: number
    true_conflicts: { count: number; warned_before_arrival: number; recall: number; lead_time_s: { p5: number; p50: number; p95: number }; warned_with_at_least_s: Record<string, number> }
    no_conflict: Record<string, { count: number; amber_shown: number; amber_rate: number }>
    predictor_compute_ms: { p50: number; p99: number }
    assumptions: { position_noise_m: number; missed_detection_rate: number; fps: number }
  }
  latency: null | {
    deliver_post_ms: { concurrency: number; p50: number; p99: number; throughput_per_s: number; errors: number }[]
    trigger_to_render_ack_ms: { poll_interval_ms: number; p50: number; p99: number }[]
    helmet_hud_budget_modelled: { total_ms: { p50: number; p99: number }; mean_by_hop_ms: Record<string, number> }
  }
}

const pct = (v: number) => `${(v * 100).toFixed(v > 0.9995 || v < 0.0005 ? 0 : 1)}%`
const NO_CONFLICT_LABEL: Record<string, string> = {
  turn_clear: 'Car turns and clears 3–6 s early',
  waits: 'Car waits in the turn pocket',
  no_turner: 'Car drives straight on in the other lane',
}
const HOP_LABEL: Record<string, [string, string]> = {
  sense: ['Camera frame + detection and tracking', 'measured vision latency + frame wait'],
  decide: ['Decision + warning store', 'measured'],
  cellular: ['5G, backend to phone', 'assumed'],
  phone: ['Phone relay', 'assumed'],
  ble: ['Bluetooth LE', 'assumed'],
  hud: ['Helmet light, tone, display', 'assumed'],
}

export function Insights() {
  const [summary, setSummary] = useState<Summary | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let cancelled = false
    fetch(`${API_BASE}/validation/summary`, { cache: 'no-store' })
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error('bad status'))))
      .then((data: Summary) => { if (!cancelled) setSummary(data) })
      .catch(() => { if (!cancelled) setFailed(true) })
    return () => { cancelled = true }
  }, [])

  const header = <PageHeader code="Workspace 04 · M05" title="Insights" description="How the prediction engine and the warning path perform in controlled tests." />
  if (failed) return <>{header}<StatePanel kind="unavailable" description="Validation results could not be loaded. The backend is unreachable." /></>
  if (!summary) return <>{header}<StatePanel kind="loading" description="Loading validation results." /></>
  const { accuracy, latency } = summary
  if (!accuracy && !latency) {
    return <>{header}<StatePanel kind="empty" title="No validation runs yet" description={<>Run <code>python -m validation.monte_carlo</code> and <code>python -m validation.latency_stress</code> from the backend folder.</>} /></>
  }

  return (
    <>
      {header}
      <p className="notice notice-caution" role="note">
        <strong>Simulated and loopback results.</strong> These numbers come from a physics model and from this machine. They are not real-world accuracy, cellular proof or evidence of fewer crashes.
      </p>

      {accuracy && (
        <section aria-label="Prediction accuracy">
          <h2 className="section-title">Prediction engine · {accuracy.encounters.toLocaleString('en-US')} simulated encounters</h2>
          <div className="stat-grid">
            <div className="stat-tile stat-tile-major"><p className="stat-label">True conflicts warned</p><p className="stat-value">{pct(accuracy.true_conflicts.recall)}</p><p className="stat-hint">{accuracy.true_conflicts.warned_before_arrival.toLocaleString('en-US')} of {accuracy.true_conflicts.count.toLocaleString('en-US')}</p></div>
            <div className="stat-tile stat-tile-major"><p className="stat-label">Median lead time</p><p className="stat-value">{accuracy.true_conflicts.lead_time_s.p50.toFixed(1)}<span className="stat-unit">s</span></p><p className="stat-hint">5th percentile {accuracy.true_conflicts.lead_time_s.p5.toFixed(1)} s</p></div>
            <div className="stat-tile stat-tile-major"><p className="stat-label">At least 1.5 s of warning</p><p className="stat-value">{pct(accuracy.true_conflicts.warned_with_at_least_s['1.5'])}</p><p className="stat-hint">of true conflicts</p></div>
            <div className="stat-tile"><p className="stat-label">Decision time</p><p className="stat-value">{accuracy.predictor_compute_ms.p50.toFixed(2)}<span className="stat-unit">ms</span></p><p className="stat-hint">99th percentile {accuracy.predictor_compute_ms.p99.toFixed(2)} ms</p></div>
          </div>
          <div className="panel table-wrap">
            <table className="measurement-table">
              <thead><tr><th>When there is no conflict</th><th>Runs</th><th>Amber shown</th><th>Note</th></tr></thead>
              <tbody>
                {Object.entries(accuracy.no_conflict).map(([key, row]) => (
                  <tr key={key}><td>{NO_CONFLICT_LABEL[key] ?? key}</td><td>{row.count.toLocaleString('en-US')}</td><td>{pct(row.amber_rate)}</td><td>{key === 'no_turner' ? 'false alerts' : 'early caution by design'}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="panel-footnote">Model: {accuracy.assumptions.fps} frames/s, {accuracy.assumptions.position_noise_m} m position noise, {pct(accuracy.assumptions.missed_detection_rate)} missed detections.</p>
        </section>
      )}

      {latency && (
        <section aria-label="Latency">
          <h2 className="section-title">Warning path latency</h2>
          <div className="stat-grid">
            <div className="stat-tile stat-tile-major"><p className="stat-label">Camera to helmet, median</p><p className="stat-value">{latency.helmet_hud_budget_modelled.total_ms.p50.toFixed(0)}<span className="stat-unit">ms</span></p><p className="stat-hint">modelled · 99th percentile {latency.helmet_hud_budget_modelled.total_ms.p99.toFixed(0)} ms</p></div>
            <div className="stat-tile stat-tile-major"><p className="stat-label">Warning API</p><p className="stat-value">{latency.deliver_post_ms[0].p50.toFixed(0)}<span className="stat-unit">ms</span></p><p className="stat-hint">measured over loopback</p></div>
            <div className="stat-tile"><p className="stat-label">Throughput under load</p><p className="stat-value">{Math.max(...latency.deliver_post_ms.map((r) => r.throughput_per_s)).toFixed(0)}<span className="stat-unit">/s</span></p><p className="stat-hint">{latency.deliver_post_ms.reduce((n, r) => n + r.errors, 0)} failed requests</p></div>
          </div>
          <div className="panel table-wrap">
            <table className="measurement-table">
              <thead><tr><th>Hop</th><th>Mean</th><th>Basis</th></tr></thead>
              <tbody>
                {Object.entries(latency.helmet_hud_budget_modelled.mean_by_hop_ms).map(([key, ms]) => (
                  <tr key={key}><td>{HOP_LABEL[key]?.[0] ?? key}</td><td>{ms.toFixed(0)} ms</td><td>{HOP_LABEL[key]?.[1] ?? ''}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </>
  )
}
