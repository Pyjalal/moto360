import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { API_BASE, describeError, downloadJson } from './api'
import { ScenarioMap } from './ScenarioMap'
import type { SceneResult } from './ScenarioMap'
import { StatePanel } from './StatePanel'

type Source = { scenario_id: string } | { event_id: string }
type Outcomes = { conflict_episodes: number; warning_lead_s: number | null }
type Report = {
  original: SceneResult
  alternative: SceneResult
  outcomes: { original: Outcomes; alternative: Outcomes; turning_vehicle_delay_s: number | null }
  assumptions: { model_action: { applied: boolean; reason?: string } }
  approval: string
  limitations: string[]
}
type Intervention = 'caution' | 'layout' | 'protected_phase'
const defaults = {
  intervention: 'caution' as Intervention, response: 'responds', reaction_delay_s: '0.5',
  hesitation_s: '1', braking_mps2: '4', setback_m: '2', phase_clearance_s: '2',
  feasible: false, signalised: false, track_id: '',
}

function seconds(value: number | null) {
  return value == null ? 'Unavailable' : `${value.toFixed(2)} s`
}

export function InterventionLab({ source, tracks }: { source: Source | null; tracks: SceneResult['tracks'] }) {
  const [settings, setSettings] = useState(defaults)
  const [report, setReport] = useState<{ settings: typeof defaults; data: Report } | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [index, setIndex] = useState(0)
  const [playing, setPlaying] = useState(false)
  const controller = useRef<AbortController | null>(null)
  useEffect(() => () => controller.current?.abort(), [])

  const result = report?.settings === settings ? report.data : null
  const frames = result?.original.frames
  const atEnd = !!frames && index >= frames.length - 1
  const isCaution = settings.intervention === 'caution'
  const protectedPhase = settings.intervention === 'protected_phase'
  const vehicles = tracks.filter((track) => track.class !== 'motorcycle')
  const trackId = settings.track_id || String(vehicles[0]?.track_id ?? '')
  const assessed = isCaution || (settings.feasible && (!protectedPhase || settings.signalised))

  useEffect(() => {
    if (!frames || !playing || atEnd) return
    const wait = (frames[index + 1].t_s - frames[index].t_s) * 1000
    const timer = window.setTimeout(() => setIndex(index + 1), Math.max(16, wait))
    return () => window.clearTimeout(timer)
  }, [frames, index, playing, atEnd])

  async function compare(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!source || !assessed || !trackId) return
    const control = new AbortController()
    controller.current?.abort()
    controller.current = control
    setError(null)
    setLoading(true)
    setReport(null)
    setPlaying(false)
    setIndex(0)
    try {
      const response = await fetch(`${API_BASE}/intervention-lab/compare`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, signal: control.signal,
        body: JSON.stringify({
          ...source, ...settings, track_id: Number(trackId), reaction_delay_s: Number(settings.reaction_delay_s),
          hesitation_s: Number(settings.hesitation_s), braking_mps2: Number(settings.braking_mps2),
          setback_m: Number(settings.setback_m), phase_clearance_s: Number(settings.phase_clearance_s),
        }),
      })
      const data = await response.json()
      if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : `HTTP ${response.status}`)
      if (!control.signal.aborted) setReport({ settings, data })
    } catch (err) {
      if (!control.signal.aborted) setError(describeError(err, 'Could not compare outcomes'))
    } finally {
      if (!control.signal.aborted) setLoading(false)
    }
  }

  const change = (patch: Partial<typeof defaults>) => {
    setSettings({ ...settings, ...patch })
    setError(null)
  }
  const number = (name: 'reaction_delay_s' | 'hesitation_s' | 'braking_mps2' | 'setback_m' | 'phase_clearance_s', label: string, min: number, max: number) => (
    <label>{label}<input type="number" required min={min} max={max} step="0.1" value={settings[name]}
      onChange={(event) => change({ [name]: event.target.value })} /></label>
  )
  return (
    <section className="panel calib-controls" id="intervention-lab" aria-labelledby="intervention-heading">
      <h2 id="intervention-heading">Intervention Lab</h2>
      <p className="calib-hint">Compare the original scene with a simulated intervention from the same positions and speeds. Scenario Lab adjustments do not change the reference.</p>
      <p className="calib-hint">Simulated outcomes do not prove real crashes were avoided or establish real-world safety.</p>
      {!source || !vehicles.length ? (
        <StatePanel kind="empty" compact title="Load a scene with a motorcycle and turning vehicle" description="Use the Scenario Lab sources above to select a controlled scenario or a calibrated recording." />
      ) : (
        <form onSubmit={compare}>
          <fieldset disabled={loading} className="intervention-controls">
            <legend>Simulation assumptions</legend>
            <div className="calib-row">
              <label>Intervention
                <select value={settings.intervention} onChange={(event) => change({
                  intervention: event.target.value as Intervention, feasible: false, signalised: false,
                })}>
                  <option value="caution">Roadside caution</option>
                  <option value="layout">Layout with upstream hold line</option>
                  <option value="protected_phase">Protected signal phase</option>
                </select>
              </label>
              <label>Turning vehicle<select value={trackId} onChange={(event) => change({ track_id: event.target.value })}>
                {vehicles.map((vehicle) => <option key={vehicle.track_id} value={vehicle.track_id}>#{vehicle.track_id} · {vehicle.class}</option>)}
              </select></label>
              {number('braking_mps2', 'Braking rate (m/s²)', 0.5, 10)}
            </div>
            <div className="calib-row">
              {isCaution ? (
                <>
                  <label>Driver response<select value={settings.response} onChange={(event) => change({ response: event.target.value })}>
                    <option value="responds">Responds</option><option value="delays">Delays response</option><option value="ignores">Ignores caution</option>
                  </select></label>
                  {settings.response !== 'ignores' && number('reaction_delay_s', 'Reaction time (s)', 0, 10)}
                  {settings.response === 'delays' && number('hesitation_s', 'Additional hesitation (s)', 0, 10)}
                </>
              ) : (
                <>
                  {number('setback_m', 'Hold line before conflict zone (m)', 0.5, 20)}
                  {protectedPhase && number('phase_clearance_s', 'Phase clearance (s)', 0.5, 10)}
                </>
              )}
            </div>
            {!isCaution && <div className="intervention-feasibility">
              <label><input type="checkbox" checked={settings.feasible} onChange={(event) => change({ feasible: event.target.checked })} /> Feasible design identified</label>
              {protectedPhase && <label><input type="checkbox" checked={settings.signalised} onChange={(event) => change({ signalised: event.target.checked })} /> Signalised junction</label>}
            </div>}
            <button className="btn btn-primary" disabled={!assessed || loading}>Compare outcomes</button>
          </fieldset>
        </form>
      )}
      {loading && <StatePanel kind="loading" title="Simulating intervention…" compact />}
      {error && <StatePanel kind="error" title="Comparison unavailable" description={error} compact />}
      {result && frames && (
        <div className="intervention-result">
          <div className="intervention-playback">
            <div><h3>Original event</h3><ScenarioMap scene={result.original} reference={result.alternative} index={index} /></div>
            <div><h3>Simulated alternative</h3><ScenarioMap scene={result.alternative} reference={result.original} index={index} /></div>
          </div>
          <div className="calib-row">
            <button className="btn" disabled={frames.length < 2} onClick={() => { if (atEnd) setIndex(0); setPlaying(atEnd || !playing) }}>
              {playing && !atEnd ? 'Pause comparison' : 'Play comparison'}
            </button>
            <button className="btn" onClick={() => { setIndex(0); setPlaying(false) }}>Restart comparison</button>
            <label>Comparison position<input type="range" min="0" max={frames.length - 1} value={index}
              aria-valuetext={seconds(frames[index].t_s)} onChange={(event) => { setPlaying(false); setIndex(Number(event.target.value)) }} /></label>
            <output>{seconds(frames[index].t_s)} elapsed</output>
          </div>
          {!result.assumptions.model_action.applied && <p role="status">{result.assumptions.model_action.reason}</p>}
          <div className="perf-scroll" role="region" aria-label="Intervention outcomes table" tabIndex={0}>
            <table aria-label="Intervention outcomes">
              <thead><tr><th scope="col">Metric</th><th scope="col">Original</th><th scope="col">Simulated alternative</th></tr></thead>
              <tbody>
                <tr><th scope="row">Conflict-zone overlap episodes</th><td>{result.outcomes.original.conflict_episodes}</td><td>{result.outcomes.alternative.conflict_episodes}</td></tr>
                <tr><th scope="row">Warning lead to first overlap</th><td>{seconds(result.outcomes.original.warning_lead_s)}</td><td>{seconds(result.outcomes.alternative.warning_lead_s)}</td></tr>
                <tr><th scope="row">Turning vehicle delay</th><td>Reference</td><td>{seconds(result.outcomes.turning_vehicle_delay_s)}</td></tr>
              </tbody>
            </table>
          </div>
          <p role="status">{result.approval}</p>
          <ul>{result.limitations.map((limit) => <li key={limit}>{limit}</li>)}</ul>
          <button type="button" className="btn" onClick={() => downloadJson('moto360-intervention-report.json', result)}>Export intervention report</button>
        </div>
      )}
    </section>
  )
}
