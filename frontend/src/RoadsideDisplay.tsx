import { useEffect, useRef, useState, useCallback } from 'react'

interface WarningEvent {
  event_id: string
  sequence: number
  created_at: string
  expires_at: string
  junction_id: string
  camera_id: string
  state: 'caution' | 'conflict'
  reasons: string[]
}

type DisplayState = 'blank' | 'warning' | 'unavailable'

const API_BASE = import.meta.env.DEV ? `${window.location.protocol}//${window.location.hostname}:8000` : ''
// 100 ms: polling was the largest single delay in the warning path (measured 348 ms median at 500 ms).
const POLL_INTERVAL_MS = 100
const HEARTBEAT_TIMEOUT_MS = 3000

export function RoadsideDisplay() {
  const [displayState, setDisplayState] = useState<DisplayState>('unavailable')
  const [warning, setWarning] = useState<WarningEvent | null>(null)
  const [connected, setConnected] = useState(false)
  const ackedRef = useRef<Set<string>>(new Set())
  const lastHeartbeatRef = useRef<number>(Date.now())

  const sendAck = useCallback(async (w: WarningEvent) => {
    if (ackedRef.current.has(w.event_id)) return
    ackedRef.current.add(w.event_id)
    try {
      await fetch(`${API_BASE}/warning/ack`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          event_id: w.event_id,
          rendered_at: w.created_at,
        }),
      })
    } catch {
      // If ACK fails, remove from acked so we retry next poll.
      ackedRef.current.delete(w.event_id)
    }
  }, [])

  useEffect(() => {
    let mounted = true

    const poll = async () => {
      try {
        const resp = await fetch(`${API_BASE}/warning/current`)
        if (!resp.ok) throw new Error(`HTTP ${resp.status}`)
        const data: WarningEvent | null = await resp.json()
        if (!mounted) return

        lastHeartbeatRef.current = Date.now()
        setConnected(true)

        if (data) {
          setWarning(data)
          setDisplayState('warning')
          sendAck(data)
        } else {
          setWarning(null)
          setDisplayState('blank')
        }
      } catch {
        if (!mounted) return
        setConnected(false)
        setDisplayState('unavailable')
        setWarning(null)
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
      clearInterval(interval)
      clearInterval(watchdog)
    }
  }, [sendAck])

  // Full-screen wake lock: request screen wake lock to keep display on.
  useEffect(() => {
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
  }, [])

  const stateClass = displayState === 'warning' ? 'roadside-warning'
    : displayState === 'unavailable' ? 'roadside-unavailable'
    : 'roadside-blank'

  return (
    <div className={`roadside-display ${stateClass}`} aria-label="Roadside warning display">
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
      {/* Connection indicator (subtle, bottom-right) */}
      <div className="roadside-status-indicator">
        {connected ? '\u2022' : '\u2715'}
      </div>
    </div>
  )
}
