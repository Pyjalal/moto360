import { act, fireEvent, render, screen, cleanup, waitFor, within } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import { LiveIntelligence } from './LiveIntelligence'

afterEach(() => {
  cleanup()
  MockWebSocket.instances = []
})

class MockWebSocket {
  static instances: MockWebSocket[] = []
  readyState = 0
  onopen: (() => void) | null = null
  onclose: (() => void) | null = null
  onmessage: ((event: { data: string }) => void) | null = null
  onerror: (() => void) | null = null
  send() {}
  close() {}
  constructor() {
    MockWebSocket.instances.push(this)
  }
}

vi.stubGlobal('WebSocket', MockWebSocket)
vi.stubGlobal('fetch', vi.fn(async () => {
  throw new TypeError('Failed to fetch')
}))

const RUNNING_STATUS = {
  state: 'monitor',
  reasons: ['Tracking 3 road users'],
  fps: 28.4,
  processing_latency_ms: 41,
  frame_fresh: true,
  active_tracks: 3,
  lost_tracks: 0,
  running: true,
  source: '/data/clip.mp4',
  camera_id: 'cam-001',
}

const CONFLICT = {
  state: 'conflict',
  reasons: ['Arrival intervals overlap within 1.5 s', 'Paths cross at the conflict zone'],
  inputs: {},
}

const pushMessage = (payload: unknown, playback?: string) => {
  const ws = MockWebSocket.instances[MockWebSocket.instances.length - 1]
  act(() => {
    ws.onmessage?.({ data: JSON.stringify({ type: 'vision', status: { ...RUNNING_STATUS, playback }, prediction: payload }) })
  })
}

const decision = () => screen.getByLabelText('Decision state')

test('fails visible before the backend connects', () => {
  render(<LiveIntelligence />)
  expect(within(decision()).getByText('SYSTEM UNAVAILABLE')).toBeTruthy()
  expect(within(decision()).getByText('No decision received from the backend')).toBeTruthy()
  expect(screen.getByText('Live feed unavailable')).toBeTruthy()
  // No invented numbers before real data arrives.
  expect(screen.getAllByText('—').length).toBeGreaterThan(0)
  expect(screen.queryByText('0.0')).toBeNull()
})

test('shows a loading state once the socket opens but no status has arrived', async () => {
  render(<LiveIntelligence />)
  act(() => { MockWebSocket.instances[0].onopen?.() })
  await waitFor(() => {
    expect(screen.getByText('Waiting for pipeline status…')).toBeTruthy()
  })
})

test('shows an empty state when the backend is connected but no source is running', async () => {
  render(<LiveIntelligence />)
  const ws = MockWebSocket.instances[0]
  act(() => { ws.onopen?.() })
  act(() => { ws.onmessage?.({ data: JSON.stringify({ type: 'vision', status: { ...RUNNING_STATUS, running: false, state: 'unavailable', reasons: ['No video source configured'] }, prediction: { state: 'unavailable', reasons: ['No junction configured'], inputs: {} } }) }) })
  await waitFor(() => {
    expect(screen.getByText('No video source')).toBeTruthy()
    expect(within(decision()).getByText('No junction configured')).toBeTruthy()
  })
})

test('shows the live feed and a prominent conflict decision with readable reasons', async () => {
  render(<LiveIntelligence />)
  const ws = MockWebSocket.instances[0]
  act(() => { ws.onopen?.() })
  pushMessage(CONFLICT)
  await waitFor(() => {
    expect(screen.getByAltText('Live camera feed with detection overlays')).toBeTruthy()
    expect(within(decision()).getByText('CONFLICT')).toBeTruthy()
  })
  expect(within(decision()).getByText('Arrival intervals overlap within 1.5 s')).toBeTruthy()
  expect(within(decision()).getByText('Paths cross at the conflict zone')).toBeTruthy()
  expect(screen.getByText('28.4')).toBeTruthy()
  expect(screen.getByText('41 ms')).toBeTruthy()
})

test('drops stale data and fails visible when the backend disconnects', async () => {
  render(<LiveIntelligence />)
  const ws = MockWebSocket.instances[0]
  act(() => { ws.onopen?.() })
  pushMessage(CONFLICT)
  await waitFor(() => {
    expect(within(decision()).getByText('CONFLICT')).toBeTruthy()
  })
  act(() => { ws.onclose?.() })
  await waitFor(() => {
    expect(within(decision()).getByText('SYSTEM UNAVAILABLE')).toBeTruthy()
    expect(screen.getByText('Live feed unavailable')).toBeTruthy()
  })
  expect(screen.queryByAltText('Live camera feed with detection overlays')).toBeNull()
})

test('reports a failed start as a visible error', async () => {
  render(<LiveIntelligence />)
  fireEvent.change(screen.getByLabelText('Video source (MP4 path or RTSP URL)'), { target: { value: '/data/missing.mp4' } })
  const start = screen.getByRole('button', { name: 'Start' })
  expect((start as HTMLButtonElement).disabled).toBe(false)
  fireEvent.click(start)
  await waitFor(() => {
    expect(screen.getByRole('alert').textContent).toContain('Backend unreachable')
  })
})

test('continues showing fresh frames when a relevant track is lost', async () => {
  render(<LiveIntelligence />)
  const ws = MockWebSocket.instances[0]
  act(() => {
    ws.onopen?.()
    ws.onmessage?.({ data: JSON.stringify({
      type: 'vision', status: { ...RUNNING_STATUS, state: 'unavailable', lost_tracks: 1, reasons: ['Track lost'] },
      prediction: { state: 'unavailable', reasons: ['Track lost'], inputs: {} },
    }) })
  })
  expect(screen.getByAltText('Live camera feed with detection overlays')).toBeTruthy()
  expect(screen.queryByText('Initialising pipeline…')).toBeNull()
})

test('hides the Decision card while paused and restores the current decision on resume', () => {
  render(<LiveIntelligence />)
  const ws = MockWebSocket.instances[0]
  act(() => {
    ws.onopen?.()
    ws.onmessage?.({ data: JSON.stringify({
      type: 'vision',
      status: {
        ...RUNNING_STATUS, playback: 'paused', state: 'unavailable',
        frame_fresh: false, has_frame: true, reasons: ['Playback paused'],
      },
      prediction: { state: 'unavailable', reasons: ['Playback paused'], inputs: {} },
    }) })
  })
  const feed = within(screen.getByRole('region', { name: 'Live camera feed' }))
  expect(feed.getByText('PAUSED')).toBeTruthy()
  expect(feed.getByRole('img')).toBeTruthy()
  expect(within(screen.getByRole('region', { name: 'System status' })).getByText('SYSTEM UNAVAILABLE')).toBeTruthy()
  expect(screen.queryByLabelText('Decision state')).toBeNull()

  pushMessage(CONFLICT, 'playing')
  expect(within(decision()).getByText('CONFLICT')).toBeTruthy()
  expect(screen.queryByText(/Dashboard view only/)).toBeNull()
})
