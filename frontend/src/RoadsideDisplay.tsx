import { useEffect, useRef, useState, useCallback } from 'react'
import { API_BASE } from './api'
import { fetchRoadsideSignal } from './roadside'
import type { BrowserAck, WarningEvent } from './roadside'

type DisplayState = 'blank' | 'warning' | 'unavailable'

// 100 ms: polling was the largest single delay in the warning path (measured 348 ms median at 500 ms).
const POLL_INTERVAL_MS = 100
const HEARTBEAT_TIMEOUT_MS = 3000

export function RoadsideDisplay({ embedded = false, token }: { embedded?: boolean; token?: string } = {}) {
  const device = token ?? (embedded ? undefined : new URLSearchParams(window.location.hash.slice(1)).get('device') ?? undefined)
  const [displayState, setDisplayState] = useState<DisplayState>('unavailable')
  const [warning, setWarning] = useState<WarningEvent | null>(null)
  const [connected, setConnected] = useState(false)
  const [ack, setAck] = useState<BrowserAck | null>(null)
  const [label, setLabel] = useState('')
  const ackedRef = useRef<Set<string>>(new Set())
  const lastHeartbeatRef = useRef<number>(Date.now())

  const sendAck = useCallback(async (w: WarningEvent) => {
    if (embedded || ackedRef.current.has(w.event_id) || !(Date.parse(w.expires_at) > Date.now())) return
    ackedRef.current.add(w.event_id)
    try {
      const response = await fetch(`${API_BASE}${device ? '/warning/demo/ack' : '/warning/ack'}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...(device ? { Authorization: `Bearer ${device}` } : {}) },
        body: JSON.stringify({
          event_id: w.event_id,
          rendered_at: new Date().toISOString(),
        }),
      })
      if (!response.ok) throw new Error(`HTTP ${response.status}`)
    } catch {
      // If ACK fails, remove from acked so we retry next poll.
      ackedRef.current.delete(w.event_id)
    }
  }, [device, embedded])

  useEffect(() => {
    let mounted = true
    let requesting = false
    const controller = new AbortController()

    const poll = async () => {
      if (requesting) return
      requesting = true
      try {
        const data = await fetchRoadsideSignal(controller.signal, device)
        if (!mounted) return

        lastHeartbeatRef.current = Date.now()
        setConnected(true)

        if (data.state === 'warning' && Date.parse(data.warning.expires_at) > Date.now()) {
          setWarning((current) => current?.event_id === data.warning.event_id ? current : data.warning)
          setAck(data.ack ?? null)
          setLabel(data.device ?? '')
          setDisplayState('warning')
        } else {
          setWarning(null)
          setAck(null)
          setDisplayState(data.state === 'unavailable' ? 'unavailable' : 'blank')
        }
      } catch {
        if (!mounted) return
        setConnected(false)
        setDisplayState('unavailable')
        setWarning(null)
      } finally {
        requesting = false
      }
    }

    // Immediately poll, then set interval.
    poll()
    const interval = setInterval(poll, POLL_INTERVAL_MS)

    // Heartbeat watchdog: if no successful poll in HEARTBEAT_TIMEOUT_MS, go unavailable.
    const watchdog = setInterval(() => {
      if (Date.now() - lastHeartbeatRef.current > HEARTBEAT_TIMEOUT_MS) {
        setConnected(false)
        setDisplayState('unavailable')
        setWarning(null)
      }
    }, 1000)

    return () => {
      mounted = false
      controller.abort()
      clearInterval(interval)
      clearInterval(watchdog)
    }
  }, [device])

  useEffect(() => {
    if (!warning || displayState !== 'warning') return
    let painted = 0
    const scheduled = embedded ? 0 : requestAnimationFrame(() => {
      painted = requestAnimationFrame(() => { void sendAck(warning) })
    })
    const expiryTimer = window.setTimeout(() => {
      setDisplayState('blank')
      setWarning(null)
    }, Math.max(0, Date.parse(warning.expires_at) - Date.now()))
    return () => {
      cancelAnimationFrame(scheduled)
      cancelAnimationFrame(painted)
      window.clearTimeout(expiryTimer)
    }
  }, [warning, displayState, sendAck, embedded])

  // Full-screen wake lock: request screen wake lock to keep display on.
  useEffect(() => {
    if (embedded) return
    let wakeLock: WakeLockSentinel | null = null
    const requestWakeLock = async () => {
      try {
        wakeLock = await navigator.wakeLock.request('screen')
      } catch {
        // Wake lock not supported or denied — display still works.
      }
    }
    requestWakeLock()
    const onVisibility = () => {
      if (document.visibilityState === 'visible') requestWakeLock()
    }
    document.addEventListener('visibilitychange', onVisibility)
    return () => {
      document.removeEventListener('visibilitychange', onVisibility)
      wakeLock?.release()
    }
  }, [embedded])

  const fullscreenRequested = !embedded && new URLSearchParams(window.location.hash.slice(1)).get('fullscreen') === '1'

  const stateClass = displayState === 'warning' ? 'roadside-warning'
    : displayState === 'unavailable' ? 'roadside-unavailable'
    : 'roadside-blank'

  return (
    <div className={`roadside-display ${stateClass}${embedded ? ' roadside-embedded' : ''}`} aria-label="Roadside warning display">
      {fullscreenRequested && <button className="btn btn-small display-fullscreen" onClick={() => {
        void document.documentElement.requestFullscreen?.().catch(() => {})
      }}>Fullscreen</button>}
      {displayState === 'warning' && warning && (
        <div className="roadside-warning-content">
          <div className="roadside-warning-icon" aria-hidden="true">
            <svg viewBox="0 0 100 100" width="120" height="120">
              <polygon points="50,5 95,90 5,90" fill="#1a1a1a" stroke="#1a1a1a" strokeWidth="3" />
              <rect x="46" y="35" width="8" height="28" fill="#fff" />
              <rect x="46" y="70" width="8" height="8" fill="#fff" />
            </svg>
          </div>
          <div className="roadside-warning-message">AWAS MOTOSIKAL</div>
        </div>
      )}
      {displayState === 'unavailable' && (
        <div className="roadside-unavailable-content">
          <div className="roadside-unavailable-icon" aria-hidden="true">
            <svg viewBox="0 0 100 100" width="100" height="100">
              <circle cx="50" cy="50" r="42" fill="none" stroke="#888" strokeWidth="6" />
              <rect x="20" y="44" width="60" height="12" fill="#888" />
            </svg>
          </div>
          <div className="roadside-unavailable-message">SYSTEM UNAVAILABLE</div>
        </div>
      )}
      {displayState === 'blank' && (
        <div className="roadside-blank-content" />
      )}
      {embedded && (
        <div className="roadside-evidence" aria-live="polite">
          <p>{displayState === 'blank' ? 'Healthy · no active caution' : label || 'Roadside preview'}</p>
          {warning && <p>Warning #{warning.sequence} · expires {new Date(warning.expires_at).toLocaleTimeString()}</p>}
          {warning && <p>{ack ? `Browser ACK ${new Date(ack.acknowledged_at).toLocaleTimeString()}` : 'Awaiting standalone display ACK'}</p>}
        </div>
      )}
      {/* Connection indicator (subtle, bottom-right) */}
      <div className="roadside-status-indicator">
        {connected ? '\u2022' : '\u2715'}
      </div>
    </div>
  )
}
