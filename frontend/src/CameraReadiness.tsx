import { useState } from 'react'
import type { FormEvent } from 'react'
import { API_BASE, describeError, downloadJson } from './api'
import { StatePanel } from './StatePanel'

export type CoveragePoint = 'entry' | 'conflict'
export type Coverage = Record<CoveragePoint, [string, string]>

type Report = {
  classification: string
  reasons: string[]
  limitations: string[]
  observable_distance_m: number | null
  observable_time_s: number | null
  calibration_error_m: number | null
  track_continuity: number | null
  frame_fresh: boolean
  frame_age_ms: number | null
  active_tracks: number | null
  lost_tracks: number | null
  achievable_warning_lead_s: number | null
}

function amount(value: number | null, unit: string) {
  return value == null ? 'Unavailable' : `${value.toFixed(2)} ${unit}`
}

export function CameraReadiness({ junctionId, cameraId, coverage, setCoverage, frameReady, picking, pick }: {
  junctionId: string
  cameraId: string
  coverage: Coverage
  setCoverage: (value: Coverage) => void
  frameReady: boolean
  picking: CoveragePoint | null
  pick: (value: CoveragePoint | null) => void
}) {
  const [speed, setSpeed] = useState('60')
  const [visibility, setVisibility] = useState('unassessed')
  const [budget, setBudget] = useState('')
  const [report, setReport] = useState<{ key: string; data: Report } | null>(null)
  const [pending, setPending] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const inputs = {
    junction_id: junctionId, camera_id: cameraId, entry_px: coverage.entry.map(Number),
    conflict_px: coverage.conflict.map(Number), speed_kmh: Number(speed), visibility,
    delivery_budget_ms: budget === '' ? null : Number(budget),
  }
  const key = JSON.stringify([inputs, coverage])
  const result = report?.key === key ? report.data : null

  async function assess(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(null)
    setReport(null)
    setPending(true)
    try {
      const response = await fetch(`${API_BASE}/junction/readiness`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(inputs),
      })
      if (!response.ok) throw new Error(`Assessment failed (HTTP ${response.status})`)
      setReport({ key, data: await response.json() })
    } catch (err) {
      setError(describeError(err, 'Assessment failed'))
    } finally {
      setPending(false)
    }
  }

  return (
    <section className="panel calib-controls" id="camera-readiness" aria-labelledby="readiness-heading">
      <h2 id="readiness-heading">Camera Readiness Report</h2>
      <p className="calib-hint">Save the calibrated junction before assessing coverage. Mark the first continuously visible point and a point just inside the near edge of the conflict zone.</p>
      <form onSubmit={assess}>
        {(['entry', 'conflict'] as const).map((point) => {
          const label = point === 'entry' ? 'Entry' : 'Conflict'
          return (
            <div className="calib-row" key={point}>
              {(['X', 'Y'] as const).map((axis, index) => (
                <label key={axis}>{label} pixel {axis}
                  <input required type="number" step="any" min="0" value={coverage[point][index]} onChange={(event) => {
                    const coordinates: [string, string] = [...coverage[point]]
                    coordinates[index] = event.target.value
                    setCoverage({ ...coverage, [point]: coordinates })
                  }} />
                </label>
              ))}
              <button className="btn btn-small" type="button" disabled={!frameReady}
                aria-pressed={picking === point} onClick={() => pick(picking === point ? null : point)}>
                {picking === point ? 'Cancel marking' : `Mark ${point} on frame`}
              </button>
            </div>
          )
        })}
        <div className="calib-row">
          <label>Approach speed (km/h)<input required type="number" min="1" max="200" step="any" value={speed} onChange={(event) => setSpeed(event.target.value)} /></label>
          <label>Visibility
            <select value={visibility} onChange={(event) => setVisibility(event.target.value)}>
              <option value="unassessed">Unassessed</option>
              <option value="clear">Clear along approach</option>
              <option value="limited">Limited or obstructed</option>
            </select>
          </label>
          <label>Assumed delivery budget (ms)<input type="number" min="0" max="60000" step="any" value={budget} onChange={(event) => setBudget(event.target.value)} /></label>
        </div>
        <div className="calib-buttons">
          <button className="btn btn-primary" disabled={pending || !junctionId.trim() || !cameraId.trim()}>Assess camera</button>
          {result && <button className="btn" type="button" onClick={() => downloadJson(`readiness-${junctionId}-${cameraId}.json`, result)}>Export report</button>}
        </div>
      </form>
      {pending && <StatePanel kind="loading" title="Assessing camera…" compact />}
      {error && <p className="vision-error" role="alert">{error}</p>}
      {result && (
        <div aria-live="polite">
          <h3>{result.classification[0].toUpperCase() + result.classification.slice(1)}</h3>
          <dl className="readiness-metrics">
            <div><dt>Observable distance</dt><dd>{amount(result.observable_distance_m, 'm')}</dd></div>
            <div><dt>Observable time</dt><dd>{amount(result.observable_time_s, 's')}</dd></div>
            <div><dt>Calibration error</dt><dd>{amount(result.calibration_error_m, 'm')}</dd></div>
            <div><dt>Track continuity</dt><dd>{result.track_continuity == null ? 'Unavailable' : `${(100 * result.track_continuity).toFixed(1)}% (${result.active_tracks} active, ${result.lost_tracks} lost)`}</dd></div>
            <div><dt>Frame freshness</dt><dd>{result.frame_fresh ? 'Fresh' : 'Unavailable'}{result.frame_age_ms != null && ` · ${result.frame_age_ms} ms old`}</dd></div>
            <div><dt>Estimated warning lead</dt><dd>{amount(result.achievable_warning_lead_s, 's')}</dd></div>
          </dl>
          <ul>{result.reasons.map((reason) => <li key={reason}>{reason}</li>)}</ul>
          {result.limitations.map((limit) => <p className="calib-hint" key={limit}>{limit}</p>)}
        </div>
      )}
    </section>
  )
}
