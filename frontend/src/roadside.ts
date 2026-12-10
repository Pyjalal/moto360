import { API_BASE } from './api'

export interface WarningEvent {
  event_id: string
  sequence: number
  created_at: string
  expires_at: string
  junction_id: string
  camera_id: string
  state: 'caution' | 'conflict'
  reasons: string[]
  session_id?: string
  segment_id?: number
}

export type BrowserAck = { id: number; acknowledged_at: string; rendered_at: string }
export type RoadsideSignal =
  | { state: 'warning'; warning: WarningEvent; ack?: BrowserAck | null; device?: string }
  | { state: 'blank' | 'unavailable'; warning: null }

export async function fetchRoadsideSignal(signal?: AbortSignal, token?: string): Promise<RoadsideSignal> {
  const endpoint = token ? '/warning/demo/state' : '/warning/display-state'
  const headers = token ? { Authorization: `Bearer ${token}` } : undefined
  const response = await fetch(`${API_BASE}${endpoint}`, { signal, headers, cache: 'no-store' })
  if (!response.ok) throw new Error(`HTTP ${response.status}`)
  return response.json()
}

export function displayUrl(token?: string) {
  const target = new URL('/roadside-display', window.location.origin)
  if (token) target.hash = new URLSearchParams({ device: token }).toString()
  return target.toString()
}
