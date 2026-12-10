import { afterEach, expect, test, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { LiveDemo } from './LiveDemo'

const base = {
  synthetic: true,
  scenarios: [{ id: 'V02', title: 'Dangerous turn', description: 'Car turns across.' }],
  junction: { conflict_zone: [[9, 9], [11, 9], [11, 11], [9, 11]], turning_zone: [[8, 7], [12, 7], [12, 9], [8, 9]] },
}

function mockBackend(state: object, warning: object | null) {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const body = String(url).includes('/demo/warning') ? warning : state
    return { ok: true, status: 200, json: async () => body } as Response
  }))
}

afterEach(() => { cleanup(); vi.unstubAllGlobals() })

test('a running conflict shows the decision, the synthetic label and the amber mirrors', async () => {
  mockBackend({
    ...base, running: true, run: 2, scenario: base.scenarios[0], lead_time_s: 3.1, time_to_conflict_point_s: 1.4, moto_kmh: 62, decide_ms: 0.2,
    tracks: [{ track_id: 1, class: 'motorcycle', position_m: [-10, 10], estimate_m: [-10.1, 10.1], speed_kmh: 61 }],
    decision: { state: 'conflict', reasons: ['Predicted arrival overlap'] },
  }, { event_id: 'e1', state: 'conflict', expires_at: 'x' })
  render(<LiveDemo />)
  await waitFor(() => expect(screen.getByText('CONFLICT')).toBeTruthy())
  expect(screen.getByText('AWAS MOTOSIKAL')).toBeTruthy()
  expect(screen.getByText('Synthetic scenario.')).toBeTruthy()
  expect(screen.getByText('3.1 s')).toBeTruthy()
})

test('idle shows unavailable and blank mirrors, never a clear-to-go message', async () => {
  mockBackend({ ...base, running: false, scenario: null, tracks: [], decision: { state: 'unavailable', reasons: ['No scenario running'] } }, null)
  render(<LiveDemo />)
  await waitFor(() => expect(screen.getByText('SYSTEM UNAVAILABLE')).toBeTruthy())
  expect(screen.queryByText('AWAS MOTOSIKAL')).toBeNull()
})

test('an unreachable backend fails visible', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => { throw new TypeError('network') }))
  render(<LiveDemo />)
  await waitFor(() => expect(screen.getByText(/backend is unreachable/i)).toBeTruthy(), { timeout: 3000 })
})

test('offers explicit recovery and retries the selected scenario for the blocked camera session', async () => {
  const requests: unknown[] = []
  const idle = { ...base, running: false, scenario: null, tracks: [], decision: { state: 'unavailable', reasons: [] } }
  vi.stubGlobal('fetch', vi.fn(async (url: string, options?: RequestInit) => {
    if (!url.endsWith('/demo/start')) {
      return { ok: true, json: async () => url.endsWith('/demo/warning') ? null : idle }
    }
    requests.push(JSON.parse(String(options?.body)))
    return requests.length === 1
      ? { ok: false, status: 409, json: async () => ({
        detail: { message: 'MP4 playback is paused.', camera_session_id: 'clip-1' },
      }) }
      : { ok: true }
  }))
  render(<LiveDemo />)
  fireEvent.click(await screen.findByRole('button', { name: '60 km/h' }))
  fireEvent.click(screen.getByRole('button', { name: /dangerous turn/i }))
  expect((await screen.findByRole('alert')).textContent).toBe('MP4 playback is paused.')
  expect(requests).toEqual([{ scenario_id: 'V02', moto_kmh: 60, gap_s: 0, loop: true }])
  fireEvent.click(screen.getByRole('button', { name: 'Stop camera and start scenario' }))
  await waitFor(() => expect(requests).toHaveLength(2))
  expect(requests[1]).toEqual({ ...(requests[0] as object), stop_camera_session_id: 'clip-1' })
  expect(screen.queryByRole('alert')).toBeNull()
})
