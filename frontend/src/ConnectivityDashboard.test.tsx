import { render, screen, cleanup, waitFor, within } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import { ConnectivityDashboard } from './ConnectivityDashboard'

afterEach(cleanup)

const STATUS = {
  mode: 'relay',
  online: true,
  recent_count: 3,
  delivery_success_rate: 0.67,
  avg_rtt_ms: 118.4,
  last_rtt_ms: 96.2,
  expired_count: 1,
  failed_count: 1,
  clock_sync: 'NTP-synced (relay mode)',
}

const MEASUREMENTS = [
  {
    id: 1,
    event_id: 'abcdef12-1111',
    mode: 'relay',
    trigger_at: '2026-01-01T00:00:00Z',
    delivery_at: '2026-01-01T00:00:00.09Z',
    render_ack_at: '2026-01-01T00:00:00.096Z',
    expires_at: '2026-01-01T00:00:10Z',
    rtt_ms: 96.2,
    failed: false,
    failure_reason: null,
  },
  {
    id: 2,
    event_id: 'abcdef12-2222',
    mode: 'relay',
    trigger_at: '2026-01-01T00:00:01Z',
    delivery_at: null,
    render_ack_at: null,
    expires_at: '2026-01-01T00:00:11Z',
    rtt_ms: null,
    failed: true,
    failure_reason: 'No render ACK received',
  },
]

function mockApi(status: unknown = STATUS, measurements: unknown = MEASUREMENTS) {
  const fn = vi.fn(async (url: string) => {
    if (url.endsWith('/connectivity/status')) return { ok: true, json: async () => status }
    if (url.endsWith('/connectivity/measurements')) return { ok: true, json: async () => measurements }
    return { ok: false, json: async () => ({ detail: 'Not found' }) }
  })
  vi.stubGlobal('fetch', fn)
  return fn
}

const tile = (label: string) => screen.getByText(label).closest('.stat-tile') as HTMLElement

test('shows a loading state until the first response arrives', () => {
  vi.stubGlobal('fetch', vi.fn(() => new Promise(() => {})))
  render(<ConnectivityDashboard />)
  expect(screen.getByText('Loading connectivity measurements…')).toBeTruthy()
})

test('shows latency and delivery values as large stat tiles', async () => {
  mockApi()
  render(<ConnectivityDashboard />)
  await waitFor(() => {
    expect(screen.getByText('Last RTT')).toBeTruthy()
  })
  expect(tile('Last RTT').textContent).toContain('96.2')
  expect(tile('Average RTT').textContent).toContain('118.4')
  expect(tile('Delivery success').textContent).toContain('67%')
  expect(tile('Recent measurements').textContent).toContain('3')
  expect(tile('Delivered late').textContent).toContain('1')
  expect(tile('Failed deliveries').textContent).toContain('1')
  expect(within(screen.getByLabelText('Connectivity status')).getByText('ONLINE')).toBeTruthy()
  expect(within(screen.getByLabelText('Connectivity status')).getByText('relay')).toBeTruthy()
})

test('shows the existing delivery table', async () => {
  mockApi()
  render(<ConnectivityDashboard />)
  await waitFor(() => {
    expect(screen.getAllByText('abcdef12')).toHaveLength(2)
  })
  expect(screen.getByText('OK')).toBeTruthy()
  expect(screen.getByText('FAILED: No render ACK received')).toBeTruthy()
  expect(screen.getByText('96.2 ms')).toBeTruthy()
})

test('shows an explicit empty state when no warnings have been measured', async () => {
  mockApi({ ...STATUS, online: false, recent_count: 0, delivery_success_rate: 0, avg_rtt_ms: null, last_rtt_ms: null, expired_count: 0, failed_count: 0 }, [])
  render(<ConnectivityDashboard />)
  await waitFor(() => {
    expect(screen.getByText('No measurements yet')).toBeTruthy()
    expect(screen.getByText('Deliver a warning to see timing.')).toBeTruthy()
  })
  // No data must read as "no value", never as a measured zero.
  expect(tile('Last RTT').textContent).toContain('—')
  expect(tile('Average RTT').textContent).toContain('—')
  expect(tile('Delivery success').textContent).toContain('—')
  expect(within(screen.getByLabelText('Connectivity status')).getByText('OFFLINE')).toBeTruthy()
})

test('fails visible when the backend is unreachable instead of showing an empty timeline', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => {
    throw new TypeError('Failed to fetch')
  }))
  render(<ConnectivityDashboard />)
  await waitFor(() => {
    expect(screen.getByText('SYSTEM UNAVAILABLE')).toBeTruthy()
    expect(screen.getByText(/could not be loaded/)).toBeTruthy()
  })
  expect(screen.queryByText('No measurements yet')).toBeNull()
  expect(screen.queryByText('Last RTT')).toBeNull()
})

test('contains no safe or green state wording', async () => {
  mockApi()
  render(<ConnectivityDashboard />)
  await waitFor(() => {
    expect(screen.getByText('Last RTT')).toBeTruthy()
  })
  expect(screen.queryByText(/\bsafe\b/i)).toBeNull()
  expect(screen.queryByText(/\bclear\b/i)).toBeNull()
})
