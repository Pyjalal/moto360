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
}

export type RoadsideSignal =
  | { state: 'warning'; warning: WarningEvent }
  | { state: 'blank' | 'unavailable'; warning: null }

export async function fetchRoadsideSignal(signal?: AbortSignal): Promise<RoadsideSignal> {
  const response = await fetch(`${API_BASE}/warning/display-state`, { signal, cache: 'no-store' })
  if (!response.ok) throw new Error(`HTTP ${response.status}`)
  return response.json()
}
