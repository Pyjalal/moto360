import { render, screen, cleanup, waitFor } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import { RoadsideDisplay } from './RoadsideDisplay'

afterEach(cleanup)

// Stub navigator.wakeLock (not available in jsdom).
const mockWakeLock = {
  request: vi.fn().mockResolvedValue({ release: vi.fn() }),
}
vi.stubGlobal('navigator', { ...navigator, wakeLock: mockWakeLock })

function mockFetch(response: { ok: boolean; json: () => Promise<unknown> } | null) {
  const fn = vi.fn(async (url: string, _init?: RequestInit) => {
    void _init
    if (response === null) throw new Error('Network error')
    if (url.endsWith('/warning/ack')) return response
    return { ...response, json: async () => {
      const warning = await response.json()
      return { state: warning ? 'warning' : 'blank', warning }
    } }
  })
  vi.stubGlobal('fetch', fn)
  return fn
}

const SAMPLE_WARNING = {
  event_id: 'abc-123',
  sequence: 1,
  created_at: '2026-01-01T00:00:00+00:00',
  expires_at: new Date(Date.now() + 60_000).toISOString(),
  junction_id: 'MY-001',
  camera_id: 'CAM 01',
  state: 'caution',
  reasons: ['Motorcycle approaching'],
}

test('shows SYSTEM UNAVAILABLE when connection fails', async () => {
  mockFetch(null)
  render(<RoadsideDisplay />)
  await waitFor(() => {
    expect(screen.getByText('SYSTEM UNAVAILABLE')).toBeTruthy()
  })
})

test('shows blank screen when no active warning', async () => {
  mockFetch({ ok: true, json: async () => null })
  render(<RoadsideDisplay />)
  await waitFor(() => {
    // Blank state: no AWAS MOTOSIKAL, no SYSTEM UNAVAILABLE
    expect(screen.queryByText('AWAS MOTOSIKAL')).toBeNull()
    expect(screen.queryByText('SYSTEM UNAVAILABLE')).toBeNull()
  })
})

test('shows AWAS MOTOSIKAL when warning is active', async () => {
  const fetchMock = mockFetch({ ok: true, json: async () => SAMPLE_WARNING })
  render(<RoadsideDisplay />)
  await waitFor(() => {
    expect(screen.getByText('AWAS MOTOSIKAL')).toBeTruthy()
  })
  // ACK should have been sent.
  await waitFor(() => {
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/warning/ack',
      expect.objectContaining({ method: 'POST' }),
    )
  })
  const ack = fetchMock.mock.calls.find(([url]) => url.endsWith('/warning/ack'))
  expect(Date.parse(JSON.parse(String(ack?.[1]?.body)).rendered_at)).toBeGreaterThan(Date.parse(SAMPLE_WARNING.created_at))
})

test('the embedded warning preview never submits an acknowledgement', async () => {
  const fetchMock = mockFetch({ ok: true, json: async () => SAMPLE_WARNING })
  render(<RoadsideDisplay embedded />)
  await waitFor(() => expect(screen.getByText('AWAS MOTOSIKAL')).toBeTruthy())
  expect(screen.getByText('Awaiting standalone display ACK')).toBeTruthy()
  expect(fetchMock.mock.calls.some(([url]) => url.endsWith('/warning/ack'))).toBe(false)
})

test('same amber for conflict state', async () => {
  mockFetch({
    ok: true,
    json: async () => ({ ...SAMPLE_WARNING, state: 'conflict', reasons: ['path overlap'] }),
  })
  render(<RoadsideDisplay />)
  await waitFor(() => {
    expect(screen.getByText('AWAS MOTOSIKAL')).toBeTruthy()
  })
  // No green/safe text should appear.
  expect(screen.queryByText('SAFE')).toBeNull()
  expect(screen.queryByText('CLEAR')).toBeNull()
})

test('no green or safe state anywhere', async () => {
  mockFetch({ ok: true, json: async () => null })
  render(<RoadsideDisplay />)
  await waitFor(() => {
    expect(screen.queryByText('AWAS MOTOSIKAL')).toBeNull()
  })
  // Ensure no safe/green text.
  expect(screen.queryByText('SAFE')).toBeNull()
  expect(screen.queryByText('CLEAR')).toBeNull()
  expect(screen.queryByText('GO')).toBeNull()
})

test('transitions from warning to blank when warning expires', async () => {
  let currentResponse: unknown = SAMPLE_WARNING
  mockFetch({
    ok: true,
    json: async () => currentResponse,
  })
  render(<RoadsideDisplay />)
  await waitFor(() => {
    expect(screen.getByText('AWAS MOTOSIKAL')).toBeTruthy()
  })
  // Warning expires (backend returns null).
  currentResponse = null
  await waitFor(() => {
    expect(screen.queryByText('AWAS MOTOSIKAL')).toBeNull()
    expect(screen.queryByText('SYSTEM UNAVAILABLE')).toBeNull()
  })
})
