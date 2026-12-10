import { useEffect, useState } from 'react'
import { API_BASE, apiError, describeError } from './api'
import { PageHeader } from './PageHeader'
import { StatePanel } from './StatePanel'

type Count = { count: number; total: number }
type Average = { mean: number | null; samples: number }
type Model = {
  recall: Count
  conflict_state_recall: Count
  false_warnings: Count
  lead_time_s: Average
  delivery_success: Count
  delivery_delay_ms: Average
  expiry_count: number
  abstention: Count
}
type Receipt = { modeled_delay_ms: number | null; outcome: 'accepted' | 'dropped' | 'expired' }
type Outcome = { first_warning_t_s: number | null; delivery: Receipt | null }
type Case = {
  case_id: string
  category: string
  conflict_t_s: number | null
  outcomes: Record<'A' | 'B' | 'C', Outcome>
}
type Transport = { success: Count; expiry_count: number; delivery_delay_ms: Average; trigger_to_ack_ms: Average }
type Report = {
  controlled: {
    dataset: string
    dataset_sha256: string
    case_counts: Record<'dangerous' | 'normal_safe' | 'visibility_failure' | 'connectivity_failure', number>
    models: Record<'A' | 'B' | 'C', Model>
    sensing: { detection: Count; track_continuity: Count }
    position_error_m: Average
    cases: Case[]
  }
  recorded_transport: { modes: Record<'local' | 'relay', Transport> }
}

const columns = [['A', 'Approach only'], ['B', 'Fixed trajectory'], ['C', 'MOTO360']] as const
const categories = [
  ['dangerous', 'Dangerous conflicts'], ['normal_safe', 'Normal or safe turns'],
  ['visibility_failure', 'Visibility failures'], ['connectivity_failure', 'Connectivity failures'],
] as const
const fraction = ({ count, total }: Count) => `${count} / ${total}`
const average = ({ mean, samples }: Average, unit: string) => (
  mean == null ? 'Unavailable (0 samples)' : `${mean.toFixed(2)} ${unit} (${samples})`
)
const comparisonRows: [string, (model: Model) => string][] = [
  ['Warning recall', (model) => fraction(model.recall)],
  ['Conflict-state recall', (model) => fraction(model.conflict_state_recall)],
  ['False warnings', (model) => fraction(model.false_warnings)],
  ['Mean warning lead (samples)', (model) => average(model.lead_time_s, 's')],
  ['Abstention frames', (model) => fraction(model.abstention)],
  ['Modeled delivery success', (model) => fraction(model.delivery_success)],
  ['Mean modeled delivery delay (samples)', (model) => average(model.delivery_delay_ms, 'ms')],
  ['Modeled expiries', (model) => String(model.expiry_count)],
]

function caseOutcome(outcome: Outcome) {
  if (outcome.first_warning_t_s == null) return 'No warning'
  return `${outcome.first_warning_t_s.toFixed(2)} s · ${outcome.delivery?.outcome ?? 'Unavailable'}`
}

export function PerformanceLab() {
  const [report, setReport] = useState<Report | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [attempt, setAttempt] = useState(0)
  const endpoint = `${API_BASE}/performance-lab/report`

  useEffect(() => {
    const control = new AbortController()
    fetch(endpoint, { signal: control.signal }).then(async (response) => {
      if (!response.ok) throw await apiError(response, 'Performance Lab')
      const data: Report = await response.json()
      if (!control.signal.aborted) setReport(data)
    }).catch((err) => {
      if (!control.signal.aborted) setError(describeError(err, 'Evaluation could not be loaded'))
    })
    return () => control.abort()
  }, [endpoint, attempt])

  const controlled = report?.controlled
  const modes = report?.recorded_transport.modes
  const hasReceipts = modes && Object.values(modes).some((mode) => mode.success.total > 0)

  return (
    <>
      <PageHeader code="Workspace 04 · M05" title="Insights" description="Compare prediction behavior and inspect the evidence behind the results." />
      {!report && !error && <StatePanel kind="loading" title="Loading held-out comparison…" />}
      {error && <StatePanel kind="unavailable" description={error}
        action={<button className="btn" onClick={() => { setError(null); setAttempt((value) => value + 1) }}>Retry evaluation</button>} />}
      {controlled && (
        <>
          <section className="panel perf-panel" id="performance-comparison" aria-labelledby="performance-heading">
            <div className="panel-header">
              <h2 id="performance-heading">Performance Lab</h2>
              <a className="btn" href={`${endpoint}?include_evidence=true`}>Export raw evidence</a>
            </div>
            <p>Controlled physics holdout. All three models receive the same observations. These results do not validate real-world road safety.</p>
            <dl className="perf-summary">
              {categories.map(([key, label]) => <div key={key}><dt>{label}</dt><dd>{controlled.case_counts[key]}</dd></div>)}
            </dl>
            <div className="perf-scroll" role="region" aria-label="Model comparison table" tabIndex={0}>
              <table aria-label="Controlled prediction and delivery comparison">
                <thead><tr><th scope="col">Metric</th>{columns.map(([key, label]) => <th scope="col" key={key}>{key} · {label}</th>)}</tr></thead>
                <tbody>{comparisonRows.map(([label, get]) => (
                  <tr key={label}><th scope="row">{label}</th>{columns.map(([key]) => <td key={key}>{get(controlled.models[key])}</td>)}</tr>
                ))}</tbody>
              </table>
            </div>
            <p className="calib-hint">Warning recall counts dangerous cases warned before physical conflict. False warnings count normal or safe cases with any warning. Modeled delivery uses the first warning in each case and a fixed transport fault or delay.</p>
            <dl className="perf-summary">
              <div><dt>Generated detections</dt><dd>{fraction(controlled.sensing.detection)}</dd></div>
              <div><dt>Track continuity</dt><dd>{fraction(controlled.sensing.track_continuity)}</dd></div>
              <div><dt>Mean position error (samples)</dt><dd>{average(controlled.position_error_m, 'm')}</dd></div>
            </dl>
            <p className="calib-hint">Track continuity counts consecutive frame pairs with the same usable track. Position error uses calibrated track estimates matched to generated truth.</p>
            <details>
              <summary>Inspect case outcomes and dataset identity</summary>
              <p className="perf-digest"><code>{controlled.dataset}</code> · SHA-256 <code>{controlled.dataset_sha256}</code></p>
              <div className="perf-scroll" role="region" aria-label="Case outcomes table" tabIndex={0}>
                <table>
                  <thead><tr><th scope="col">Case</th><th scope="col">Condition</th><th scope="col">Physical conflict</th>{columns.map(([key]) => <th scope="col" key={key}>{key} · first warning</th>)}</tr></thead>
                  <tbody>{controlled.cases.map((item) => (
                    <tr key={item.case_id}><th scope="row">{item.case_id}</th><td>{categories.find(([key]) => key === item.category)?.[1] ?? item.category}</td>
                      <td>{item.conflict_t_s == null ? 'None' : `${item.conflict_t_s.toFixed(2)} s`}</td>
                      {columns.map(([key]) => <td key={key}>{caseOutcome(item.outcomes[key])}</td>)}
                    </tr>
                  ))}</tbody>
                </table>
              </div>
            </details>
          </section>
          <section className="panel perf-panel" aria-labelledby="recorded-delivery-heading">
            <h2 id="recorded-delivery-heading">Recorded connectivity</h2>
            <p>Latest 100 available records from Connectivity, independent of the holdout. Local measurements may be from the same machine or LAN.</p>
            {!hasReceipts ? (
              <StatePanel kind="empty" title="No connectivity measurements recorded" description="Delivery delay and render acknowledgement timing are unavailable." compact />
            ) : modes && (
              <div className="perf-scroll" role="region" aria-label="Recorded delivery table" tabIndex={0}>
                <table>
                  <thead><tr><th scope="col">Mode</th><th scope="col">Acknowledged in time</th><th scope="col">Delivery delay (samples)</th><th scope="col">Trigger to ACK (samples)</th><th scope="col">Expiries</th></tr></thead>
                  <tbody>{(['local', 'relay'] as const).map((mode) => (
                    <tr key={mode}><th scope="row">{mode}</th><td>{fraction(modes[mode].success)}</td><td>{average(modes[mode].delivery_delay_ms, 'ms')}</td>
                      <td>{average(modes[mode].trigger_to_ack_ms, 'ms')}</td><td>{modes[mode].expiry_count}</td>
                    </tr>
                  ))}</tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}
    </>
  )
}
