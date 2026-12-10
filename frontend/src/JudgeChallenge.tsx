import { useEffect, useState } from 'react'
import { API_BASE } from './api'
import { fetchRoadsideSignal } from './roadside'
import type { RoadsideSignal } from './roadside'
import { pairedDisplayToken } from './DisplayLauncher'

const steps = [
  {
    name: 'Qualify', path: '/sites', target: 'camera-readiness',
    instruction: 'Mark the observable approach, change the approach speed, then assess the saved camera. Inspect which evidence is missing.',
  },
  {
    name: 'Observe', path: '/', target: 'live-camera-controls',
    instruction: 'Choose an authorised MP4 from Local footage or Browse MP4. Use the camera ID calibrated in Sites and open it as demonstration playback.',
  },
  {
    name: 'Predict', path: '/', target: 'live-decision', fallback: 'live-camera-feed',
    instruction: 'Compare the solid measured trails with the dashed forecast. Read the decision, its reasons and the marked conflict location when available.',
  },
  {
    name: 'Warn', path: '/', target: 'show-roadside',
    instruction: 'Show the roadside preview and pair an authorised display. Open its link and check for a browser ACK if the predictor issues a caution.',
  },
  {
    name: 'Challenge', path: '/safety-lab', target: 'scenario-adjustments', fallback: 'scenario-source-controls',
    instruction: 'Load a controlled turn or recording. Change speed, distance or vehicle type and compare the recalculated decision and time to conflict.',
  },
  {
    name: 'Break', path: '/', target: 'stop-vision', fallback: 'live-camera-controls',
    instruction: 'With the paired display open, pause playback or use Stop. Confirm SYSTEM UNAVAILABLE, then resume or restart the source to restore frames.',
  },
  {
    name: 'Replay', path: '/safety-lab', target: 'stored-scene', fallback: 'scenario-source-controls',
    instruction: 'Replay a previously saved event, then open Operator Workflow and assign an owner to the incident follow-up.',
  },
  {
    name: 'Intervene', path: '/safety-lab', target: 'intervention-lab',
    instruction: 'Compare the original event with a simulated alternative. Change the driver’s reaction and inspect the resulting overlap, delay and warning lead.',
  },
  {
    name: 'Validate', path: '/insights', target: 'performance-comparison',
    instruction: 'Inspect A/B/C results and the held-out cases. Compare warning recall, false warnings and lead time, then open the raw evidence.',
  },
] as const

const storageKey = 'moto360-judge-challenge'
type Progress = { index: number; open: boolean; finished?: boolean }
type Ack = { id: number; rendered_at: string; acknowledged_at: string }

function readProgress(): Progress | null {
  try {
    const value = JSON.parse(localStorage.getItem(storageKey) ?? 'null')
    if (value && typeof value.open === 'boolean' && Number.isInteger(value.index) &&
        value.index >= 0 && value.index < steps.length) return value
  } catch {
    // The tour remains usable in this tab if persistent browser storage is blocked.
  }
  return null
}

function DisplayEvidence({ showAck }: { showAck: boolean }) {
  const [evidence, setEvidence] = useState<{ display: RoadsideSignal; ack: Ack | null; ackError: boolean } | null>(null)
  const [readError, setReadError] = useState(false)
  useEffect(() => {
    const controller = new AbortController()
    let timer: number
    const read = async () => {
      try {
        const token = pairedDisplayToken('recorded')
        const result = token ? await fetchRoadsideSignal(controller.signal, token) : await fetchRoadsideSignal(controller.signal)
        if (controller.signal.aborted) return
        let ack: Ack | null = null
        let ackError = false
        if (showAck && result.state === 'warning' && token) {
          ack = result.ack ?? null
        } else if (showAck && result.state === 'warning') {
          try {
            const response = await fetch(`${API_BASE}/warning/acks?event_id=${encodeURIComponent(result.warning.event_id)}`, {
              signal: controller.signal, cache: 'no-store',
            })
            if (!response.ok) throw new Error(`HTTP ${response.status}`)
            const rows: Ack[] = await response.json()
            ack = rows[0] ?? null
          } catch {
            ackError = true
          }
        }
        if (!controller.signal.aborted) {
          setReadError(false)
          setEvidence({ display: result, ack, ackError })
        }
      } catch {
        if (!controller.signal.aborted) { setReadError(true); setEvidence(null) }
      } finally {
        if (!controller.signal.aborted) timer = window.setTimeout(() => { void read() }, 1000)
      }
    }
    void read()
    return () => { controller.abort(); window.clearTimeout(timer) }
  }, [showAck])

  const { display, ack, ackError } = evidence ?? {}
  const label = readError ? 'Display state could not be read' : !display ? 'Checking…'
    : display.state === 'unavailable' ? 'SYSTEM UNAVAILABLE'
    : display.state === 'warning' ? 'AWAS MOTOSIKAL' : 'No active warning'
  return <div className="judge-evidence" aria-live="polite">
    <p>Roadside display: {label}</p>
    {showAck && display?.state === 'warning' && <p>
      Warning #{display.warning.sequence} · {display.warning.camera_id} · {ackError ? 'ACK status unavailable'
        : ack ? `ACK recorded at ${new Date(ack.acknowledged_at).toLocaleTimeString()}` : 'Awaiting display ACK'}
    </p>}
  </div>
}

export function JudgeChallenge({ path }: { path: string }) {
  const [progress, setProgress] = useState(readProgress)
  const [targetAvailable, setTargetAvailable] = useState(false)
  const step = progress ? steps[progress.index] : steps[0]
  const replayFollowUp = step.name === 'Replay' && (path === '/operator-workflow' || path === '/incidents')
  const onStepPage = step.path === path || replayFollowUp
  const targetId = replayFollowUp ? 'incident-follow-up' : step.target
  const fallbackId = 'fallback' in step ? step.fallback : undefined

  useEffect(() => {
    if (!progress?.open || !onStepPage) return
    let highlighted: HTMLElement | null = null
    const mark = () => {
      const target = document.getElementById(targetId) ??
        (fallbackId ? document.getElementById(fallbackId) : null)
      setTargetAvailable(Boolean(target))
      if (highlighted === target) return
      highlighted?.classList.remove('judge-target')
      target?.classList.add('judge-target')
      highlighted = target
    }
    mark()
    const observer = new MutationObserver(mark)
    observer.observe(document.body, { childList: true, subtree: true })
    return () => { observer.disconnect(); highlighted?.classList.remove('judge-target') }
  }, [progress?.open, onStepPage, targetId, fallbackId])

  function update(value: Progress, visit = false) {
    try { localStorage.setItem(storageKey, JSON.stringify(value)) } catch { /* Keep tab state available. */ }
    setProgress(value)
    const destination = steps[value.index].path
    if (visit && path !== destination) window.location.assign(destination)
  }

  function locate() {
    const target = document.getElementById(targetId) ??
      (fallbackId ? document.getElementById(fallbackId) : null)
    if (!target) return
    target.scrollIntoView({ block: 'center' })
    const controls = 'button:not(:disabled), input:not(:disabled), select:not(:disabled), a[href]'
    if (target.matches(controls)) target.focus({ preventScroll: true })
    else target.querySelector<HTMLElement>(controls)?.focus({ preventScroll: true })
  }

  useEffect(() => {
    if (!progress?.open) return
    const escape = (event: KeyboardEvent) => {
      if (event.key !== 'Escape' || event.defaultPrevented) return
      const next = { index: progress.index, open: false }
      try { localStorage.setItem(storageKey, JSON.stringify(next)) } catch { /* Keep tab state available. */ }
      setProgress(next)
    }
    document.addEventListener('keydown', escape)
    return () => document.removeEventListener('keydown', escape)
  }, [progress])

  const resuming = progress && !progress.finished
  return (
    <section className={progress?.open ? 'judge-challenge judge-challenge-open' : 'judge-challenge'}
      aria-label="Guided Judge Challenge">
      {!progress?.open ? (
        <button className="btn" onClick={() => update({ index: resuming ? progress.index : 0, open: true }, true)}>
          {resuming ? 'Resume challenge' : progress?.finished ? 'Restart challenge' : 'Start judge challenge'}
        </button>
      ) : (
        <>
          <div className="judge-header">
            <div><p className="eyebrow">Judge Challenge · Step {progress.index + 1} of {steps.length}</p><h2>{step.name}</h2></div>
            <button className="btn btn-small" onClick={() => update({ index: progress.index, open: false })}>Exit challenge</button>
          </div>
          <p>{step.instruction}</p>
          {step.name === 'Warn' && <DisplayEvidence key="warn" showAck />}
          {step.name === 'Break' && <DisplayEvidence key="break" showAck={false} />}
          <div className="judge-actions">
            <button className="btn btn-small" disabled={progress.index === 0} onClick={() => update({ index: progress.index - 1, open: true }, true)}>Back</button>
            {onStepPage ? <button className="btn btn-small" onClick={locate} disabled={!targetAvailable}>Find control</button>
              : <a className="btn btn-small" href={step.path}>Open step workspace</a>}
            {step.name === 'Replay' && <a className="btn btn-small" href={replayFollowUp ? '/safety-lab' : '/operator-workflow'}>
              {replayFollowUp ? 'Back to replay' : 'Open incident follow-up'}
            </a>}
            <button className="btn btn-small" onClick={() => update({ index: 0, open: true }, true)}>Restart challenge</button>
            {progress.index === steps.length - 1
              ? <button className="btn btn-primary btn-small" onClick={() => update({ index: progress.index, open: false, finished: true })}>Finish challenge</button>
              : <button className="btn btn-primary btn-small" onClick={() => update({ index: progress.index + 1, open: true }, true)}>Next</button>}
          </div>
        </>
      )}
    </section>
  )
}
