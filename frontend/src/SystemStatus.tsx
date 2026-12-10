import { useEffect, useState } from 'react'
import { API_BASE } from './api'

export type BackendHealth = 'checking' | 'online' | 'unavailable' | 'incompatible' | 'limited'

const DEFAULT_POLL_MS = 5000
const PROBE_TIMEOUT_MS = 2500

async function probeBackend(): Promise<BackendHealth> {
  const controller = new AbortController()
  const timer = window.setTimeout(() => controller.abort(), PROBE_TIMEOUT_MS)
  try {
    const resp = await fetch(`${API_BASE}/runtime`, { signal: controller.signal, cache: 'no-store' })
    if (resp.status === 404) return 'incompatible'
    if (!resp.ok) return 'unavailable'
    const body = await resp.json()
    if (body?.api_contract !== 1) return 'incompatible'
    return body.modules?.insights?.available && body.modules?.camera?.available ? 'online' : 'limited'
  } catch {
    return 'unavailable'
  } finally {
    window.clearTimeout(timer)
  }
}

/** Poll the backend and report whether it is reachable. Fails visible: any error reads as unavailable. */
export function useBackendHealth(pollIntervalMs: number = DEFAULT_POLL_MS): BackendHealth {
  const [health, setHealth] = useState<BackendHealth>('checking')

  useEffect(() => {
    let mounted = true
    let timer: number | undefined
    const check = async () => {
      const result = await probeBackend()
      if (!mounted) return
      setHealth(result)
      timer = window.setTimeout(check, pollIntervalMs)
    }
    void check()
    return () => {
      mounted = false
      if (timer !== undefined) window.clearTimeout(timer)
    }
  }, [pollIntervalMs])

  return health
}

const LABELS: Record<BackendHealth, { title: string; detail: string }> = {
  checking: { title: 'CHECKING', detail: 'Contacting backend' },
  online: { title: 'ONLINE', detail: 'Backend reachable' },
  unavailable: { title: 'SYSTEM UNAVAILABLE', detail: 'Backend unreachable' },
  incompatible: { title: 'API MISMATCH', detail: 'Restart the backend from this checkout' },
  limited: { title: 'LIMITED', detail: 'Camera dependencies or evaluation files missing' },
}

/** Persistent system-status pill shown in the app shell on every workspace page. */
export function SystemStatusPill({ pollIntervalMs }: { pollIntervalMs?: number } = {}) {
  const health = useBackendHealth(pollIntervalMs)
  const label = LABELS[health]
  return (
    <div className={`status-pill status-pill-${health}`} role="status" aria-label="Backend status">
      <span className="status-dot" aria-hidden="true" />
      <span className="status-pill-text">
        <span className="status-pill-title">{label.title}</span>
        <span className="status-pill-detail">{label.detail}</span>
      </span>
    </div>
  )
}
