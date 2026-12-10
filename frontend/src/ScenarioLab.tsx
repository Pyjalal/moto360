import { useEffect, useState } from 'react'
import { API_BASE, apiError, describeError } from './api'
import { PageHeader } from './PageHeader'
import { ScenarioMap } from './ScenarioMap'
import type { SceneResult } from './ScenarioMap'
import { StatePanel } from './StatePanel'
import { InterventionLab } from './InterventionLab'

type Example = { scenario_id: string; description: string }
type Stored = { event_id: string; event_type: string; sequence: number; recorded_at: string }
type Camera = { junction_id: string; camera_id: string }
type Source = { scenario_id: string } | { event_id: string }
const defaults = { trackId: '', speed: '1', distance: '0', vehicle: '', delay: '0' }

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, options)
  if (!response.ok) throw await apiError(response, 'Scenario Lab')
  return response.json()
}

function post(data: object, signal?: AbortSignal): RequestInit {
  return { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data), signal }
}

function seconds(value: number | null) {
  return value === null ? 'Unavailable' : `${value.toFixed(2)} s`
}

export function ScenarioLab() {
  const [examples, setExamples] = useState<Example[]>([])
  const [stored, setStored] = useState<Stored[]>([])
  const [cameras, setCameras] = useState<Camera[]>([])
  const [cameraIndex, setCameraIndex] = useState('')
  const [catalog, setCatalog] = useState<'loading' | 'ready' | 'unavailable'>('loading')
  const [catalogAttempt, setCatalogAttempt] = useState(0)
  const [catalogError, setCatalogError] = useState('')
  const [source, setSource] = useState<Source | null>(null)
  const [eventId, setEventId] = useState('')
  const [options, setOptions] = useState(defaults)
  const [scene, setScene] = useState<SceneResult | null>(null)
  const [index, setIndex] = useState(0)
  const [playing, setPlaying] = useState(false)
  const [loading, setLoading] = useState(false)
  const [recording, setRecording] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [recordError, setRecordError] = useState<string | null>(null)
  const [retry, setRetry] = useState(0)

  useEffect(() => {
    const control = new AbortController()
    const signal = control.signal
    Promise.all([
      request<Example[]>('/simulation/scenarios', { signal }),
      request<Stored[]>('/scenario-lab/events', { signal }),
      request<Camera[]>('/junctions', { signal }),
    ]).then(([examples, history, cameras]) => {
      if (signal.aborted) return
      setExamples(examples)
      setStored(history)
      setCameras(cameras)
      setCatalog('ready')
    }).catch((err) => {
      if (!signal.aborted) {
        setCatalogError(describeError(err, 'Scenario sources could not be loaded.'))
        setCatalog('unavailable')
      }
    })
    return () => control.abort()
  }, [catalogAttempt])

  const trackId = options.trackId || String(scene?.tracks[0]?.track_id ?? '')
  // A default track has no effect until a control is adjusted.
  const adjustedTrack = options.speed !== '1' || options.distance !== '0' || options.vehicle !== ''
  const selection = adjustedTrack && trackId ? Number(trackId) : null
  useEffect(() => {
    if (!source) return
    const control = new AbortController()
    const key = window.setTimeout(() => {
      setLoading(true)
      setError(null)
      setPlaying(false)
      request<SceneResult>('/scenario-lab/evaluate', post({
        ...source, track_id: selection, speed_factor: Number(options.speed),
        distance_offset_m: Number(options.distance), vehicle_class: options.vehicle || null,
        warning_delay_s: Number(options.delay),
      }, control.signal)).then((data) => {
        if (control.signal.aborted) return
        setScene(data)
        setIndex((current) => Math.min(current, data.frames.length - 1))
      }).catch((err) => {
        if (!control.signal.aborted) {
          setError(describeError(err, 'Could not evaluate the scenario'))
        }
      }).finally(() => { if (!control.signal.aborted) setLoading(false) })
    }, 150)
    return () => { window.clearTimeout(key); control.abort() }
  }, [source, selection, options, retry])

  useEffect(() => {
    if (!playing || !scene || index >= scene.frames.length - 1) return
    const wait = (scene.frames[index + 1].t_s - scene.frames[index].t_s) * 1000
    const timer = window.setTimeout(() => setIndex(index + 1), Math.max(16, wait))
    return () => window.clearTimeout(timer)
  }, [playing, scene, index])

  function load(value: Source | null) {
    setOptions(defaults)
    setError(null)
    setScene(null)
    setIndex(0)
    setPlaying(false)
    setLoading(Boolean(value))
    setSource(value)
  }

  async function record(data: object) {
    setRecording(true)
    setRecordError(null)
    try {
      const event = await request<Stored>('/scenario-lab/record', post(data))
      setStored((current) => [event, ...current])
      load({ event_id: event.event_id })
    } catch (err) {
      setRecordError(describeError(err, 'Could not record the scenario'))
    } finally {
      setRecording(false)
    }
  }

  const frame = scene?.frames[index]
  const exampleId = source && 'scenario_id' in source ? source.scenario_id : ''
  const selectedEvent = source && 'event_id' in source ? source.event_id : ''
  const atEnd = !!scene && index >= scene.frames.length - 1
  return (
    <>
      <PageHeader code="Workspace 03 · M04" title="Safety Lab" description="Replay junction evidence and test changes against the prediction engine." />
      <section className="panel calib-controls" aria-labelledby="scenario-sources" id="scenario-source-controls">
        <h2 id="scenario-sources">Scenario Lab</h2>
        <p className="calib-hint">Replay calculations stay in the lab. They never deliver roadside warnings.</p>
        {catalog === 'loading' && <StatePanel kind="loading" title="Loading scenario sources…" compact />}
        {catalog === 'unavailable' && <StatePanel kind="unavailable" description={catalogError} compact
          action={<button className="btn" onClick={() => { setCatalog('loading'); setCatalogAttempt((n) => n + 1) }}>Retry sources</button>} />}
        {catalog === 'ready' && (
          <>
            <div className="calib-row">
              <label>Controlled scenario<select value={exampleId} onChange={(event) => load(event.target.value ? { scenario_id: event.target.value } : null)}>
                <option value="">Choose a scenario</option>
                {examples.map((item) => <option key={item.scenario_id} value={item.scenario_id}>{item.scenario_id} · {item.description}</option>)}
              </select></label>
              <button className="btn" disabled={!exampleId || recording} onClick={() => void record({ scenario_id: exampleId })}>Save scenario</button>
            </div>
            <div className="calib-row">
              <label>Stored event<select id="stored-scene" value={stored.some((event) => event.event_id === selectedEvent) ? selectedEvent : ''} onChange={(event) => load(event.target.value ? { event_id: event.target.value } : null)}>
                <option value="">{stored.length ? 'Choose a recent event' : 'No events recorded'}</option>
                {stored.map((event) => <option key={event.event_id} value={event.event_id}>#{event.sequence} · {event.event_type} · {new Date(event.recorded_at).toLocaleString()}</option>)}
              </select></label>
              <form className="calib-row" onSubmit={(event) => { event.preventDefault(); if (eventId.trim()) load({ event_id: eventId.trim() }) }}>
                <label>Event ID<input value={eventId} onChange={(event) => setEventId(event.target.value)} /></label>
                <button className="btn" disabled={!eventId.trim()}>Load by ID</button>
              </form>
            </div>
            <div className="calib-row">
              <label>Capture camera<select value={cameraIndex} onChange={(event) => setCameraIndex(event.target.value)}>
                <option value="">{cameras.length ? 'Choose a saved camera' : 'No cameras saved in Sites'}</option>
                {cameras.map((camera, i) => <option key={`${camera.junction_id}/${camera.camera_id}`} value={i}>{camera.junction_id} · {camera.camera_id}</option>)}
              </select></label>
              <button className="btn" disabled={cameraIndex === '' || recording} onClick={() => void record(cameras[Number(cameraIndex)])}>Record recent tracks</button>
            </div>
          </>
        )}
        {recording && <p role="status">Saving recording…</p>}
        {recordError && <p className="vision-error" role="alert">{recordError}</p>}
      </section>
      {!source && catalog === 'ready' && <StatePanel kind="empty" title="Choose a scene to replay" description="Open a controlled scenario or a stored recording with calibrated tracks." />}
      {loading && <StatePanel kind="loading" title="Recalculating predictions…" compact />}
      {error && <StatePanel kind="error" title="Replay unavailable" description={error} action={<button className="btn" onClick={() => setRetry((n) => n + 1)}>Retry</button>} />}
      {scene && frame && (
        <section className="panel calib-controls" aria-label="Scenario playback">
          <h2>{scene.title}</h2>
          <p className="calib-hint">{scene.synthetic ? 'Controlled physics simulation' : 'Recorded camera tracks · source provenance unverified'}{error || loading ? ' · showing previous result' : adjustedTrack ? ' · modified replay' : ''}</p>
          <ScenarioMap scene={scene} index={index} />
          <div className="calib-row">
            <button className="btn" disabled={scene.frames.length < 2} onClick={() => {
              if (atEnd) setIndex(0)
              setPlaying(atEnd || !playing)
            }}>{playing && !atEnd ? 'Pause' : 'Play'}</button>
            <button className="btn" onClick={() => { setIndex(0); setPlaying(false) }}>Restart playback</button>
            <label>Playback position<input type="range" min="0" max={scene.frames.length - 1} value={index}
              aria-valuetext={seconds(frame.t_s)} onChange={(event) => { setPlaying(false); setIndex(Number(event.target.value)) }} /></label>
            <output>{seconds(frame.t_s)} elapsed</output>
          </div>
          <div className="calib-row" id="scenario-adjustments">
            <label>Vehicle track<select value={trackId} onChange={(event) => setOptions({ ...options, trackId: event.target.value })}>
              {scene.tracks.map((track) => <option key={track.track_id} value={track.track_id}>#{track.track_id} · {track.class}</option>)}
            </select></label>
            <label>Speed multiplier<input type="range" min="0" max="3" step="0.1" value={options.speed} onChange={(event) => setOptions({ ...options, speed: event.target.value })} /><output>{options.speed}×</output></label>
            <label>Distance farther back (m)<input type="range" min="-50" max="50" step="1" value={options.distance} onChange={(event) => setOptions({ ...options, distance: event.target.value })} /><output>{options.distance} m</output></label>
            <label>Vehicle type<select value={options.vehicle} onChange={(event) => setOptions({ ...options, vehicle: event.target.value })}>
              <option value="">Recorded type</option>
              {['motorcycle', 'car', 'bus', 'truck'].map((value) => <option key={value}>{value}</option>)}
            </select></label>
            <label>Warning delay (s)<input type="range" min="0" max="10" step="0.1" value={options.delay} onChange={(event) => setOptions({ ...options, delay: event.target.value })} /><output>{options.delay} s</output></label>
            <button className="btn" onClick={() => setOptions(defaults)}>Reset adjustments</button>
          </div>
          <dl className="scene-metrics">
            <div><dt>Decision</dt><dd>{frame.decision.state.toUpperCase()}</dd></div>
            <div><dt>Time to conflict</dt><dd>{seconds(frame.time_to_conflict_s)}</dd></div>
            <div><dt>Estimated warning lead</dt><dd>{seconds(scene.warning_lead_s)}</dd></div>
          </dl>
          <p className="calib-hint">Lead is the first predicted conflict time minus the planned warning time. Negative values indicate a late warning.</p>
          <ul>{frame.decision.reasons.map((reason) => <li key={reason}>{reason}</li>)}</ul>
        </section>
      )}
      <InterventionLab key={JSON.stringify(source)} source={source} tracks={scene?.tracks ?? []} />
    </>
  )
}
