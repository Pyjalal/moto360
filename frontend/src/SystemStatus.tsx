import { useEffect, useState } from 'react'

export type BackendHealth = 'checking' | 'online' | 'unavailable'

const API_BASE = import.meta.env.DEV ? `${window.location.protocol}//${window.location.hostname}:8000` : ''
const DEFAULT_POLL_MS = 5000
const PROBE_TIMEOUT_MS = 2500

/** Ask the backend /health endpoint. Any failure (network, timeout, bad payload) is "unavailable". */
async function probeBackend(): Promise<boolean> {
  const controller = new AbortController()
  const timer = window.setTimeout(() => controller.abort(), PROBE_TIMEOUT_MS)
  try {
    const resp = await fetch(`${API_BASE}/health`, { signal: controller.signal, cache: 'no-store' })
    if (!resp.ok) return false
    const body: unknown = await resp.json()
    return typeof body === 'object' && body !== null && (body as { status?: unknown }).status === 'ok'
  } catch {
    return false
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
      const reachable = await probeBackend()
      if (!mounted) return
      setHealth(reachable ? 'online' : 'unavailable')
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
