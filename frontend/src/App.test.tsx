import { render, screen, cleanup, waitFor, within } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import { App } from './App'

afterEach(cleanup)

// Stub WebSocket so the LiveIntelligence component doesn't try to connect in jsdom.
class MockWebSocket {
  static instances: MockWebSocket[] = []
  readyState = 0
  onmessage: ((event: { data: string }) => void) | null = null
  onerror: (() => void) | null = null
  send() {}
  close() {}
  constructor() {
    MockWebSocket.instances.push(this)
  }
}

vi.stubGlobal('WebSocket', MockWebSocket)

// The app shell probes the backend health endpoint. Unless a test says otherwise, the backend is down.
const fetchMock = vi.fn(async (): Promise<unknown> => {
  throw new TypeError('Failed to fetch')
})
vi.stubGlobal('fetch', fetchMock)

const renderAt = (path: string) => {
  window.history.pushState({}, '', path)
  return render(<App />)
}

test('Safety Lab fails visibly when scenario sources are unavailable', async () => {
  renderAt('/safety-lab')
  expect(screen.getByRole('heading', { name: 'Safety Lab' })).toBeTruthy()
  expect(await within(screen.getByRole('main')).findByText('SYSTEM UNAVAILABLE')).toBeTruthy()
  expect(screen.getByRole('button', { name: 'Retry sources' })).toBeTruthy()
})

test('Insights shows unavailable when the comparison cannot load', async () => {
  renderAt('/insights')
  expect(screen.getByRole('heading', { name: 'Insights' })).toBeTruthy()
  expect(await within(screen.getByRole('main')).findByText('SYSTEM UNAVAILABLE')).toBeTruthy()
  expect(screen.getByRole('button', { name: 'Retry evaluation' })).toBeTruthy()
})

test('connectivity route renders the connectivity dashboard', () => {
  const view = renderAt('/connectivity')
  expect(screen.getByRole('heading', { name: 'Connectivity' })).toBeTruthy()
  view.unmount()
})

test('roadside display route renders full-screen display without the app shell', () => {
  const view = renderAt('/roadside-display')
  expect(screen.getByLabelText('Roadside warning display')).toBeTruthy()
  expect(screen.queryByRole('navigation', { name: 'Workspaces' })).toBeNull()
  view.unmount()
})

test('incidents route renders operator workflow', () => {
  const view = renderAt('/incidents')
  expect(screen.getByRole('heading', { name: 'Operator Workflow' })).toBeTruthy()
  view.unmount()
})

test('the operator workspace has a browser route separate from the incident API', () => {
  renderAt('/operator-workflow')
  expect(screen.getByRole('heading', { name: 'Operator Workflow' })).toBeTruthy()
  expect(screen.getByRole('link', { name: /Operator Workflow/ }).getAttribute('aria-current')).toBe('page')
})

test('live intelligence route shows the vision controls and initial unavailable state', () => {
  const view = renderAt('/')
  expect(screen.getByRole('heading', { name: 'Live Intelligence' })).toBeTruthy()
  expect(within(screen.getByRole('main')).getAllByText('SYSTEM UNAVAILABLE').length).toBeGreaterThanOrEqual(1)
  expect(screen.getByLabelText('Video source (MP4 path or RTSP URL)')).toBeTruthy()
  view.unmount()
})

test('sites route shows the junction studio calibration controls', () => {
  const view = renderAt('/sites')
  expect(screen.getByRole('heading', { name: 'Sites' })).toBeTruthy()
  expect(screen.getByRole('heading', { name: 'Calibration' })).toBeTruthy()
  view.unmount()
})

test('live intelligence route shows page not found for unknown paths', () => {
  const view = renderAt('/unknown')
  expect(screen.getByRole('heading', { name: 'Page not found' })).toBeTruthy()
  view.unmount()
})

test('navigation highlights the active workspace', () => {
  const routes = [
    ['/', 'Live Intelligence'],
    ['/sites', 'Sites'],
    ['/safety-lab', 'Safety Lab'],
    ['/insights', 'Insights'],
    ['/connectivity', 'Connectivity'],
    ['/incidents', 'Operator Workflow'],
  ] as const
  for (const [path, name] of routes) {
    const view = renderAt(path)
    const nav = screen.getByRole('navigation', { name: path === '/incidents' ? 'Tools' : 'Workspaces' })
    const current = within(nav).getAllByRole('link', { current: 'page' })
    expect(current).toHaveLength(1)
    expect(current[0].textContent).toContain(name)
    view.unmount()
  }
})

test('system status pill is present on every workspace route', () => {
  for (const path of ['/', '/sites', '/safety-lab', '/insights', '/connectivity', '/incidents']) {
    const view = renderAt(path)
    expect(screen.getByLabelText('Backend status')).toBeTruthy()
    view.unmount()
  }
})

test('system status pill fails visible as SYSTEM UNAVAILABLE when the backend is unreachable', async () => {
  const view = renderAt('/safety-lab')
  const pill = screen.getByLabelText('Backend status')
  await waitFor(() => {
    expect(within(pill).getByText('SYSTEM UNAVAILABLE')).toBeTruthy()
  })
  expect(within(pill).queryByText('ONLINE')).toBeNull()
  view.unmount()
})

test('system status pill shows ONLINE when the backend health check passes', async () => {
  fetchMock.mockImplementationOnce(async () => ({ ok: true, json: async () => ({
    api_contract: 1, modules: { insights: { available: true }, camera: { available: true } },
  }) }))
  const view = renderAt('/sites')
  const pill = screen.getByLabelText('Backend status')
  await waitFor(() => {
    expect(within(pill).getByText('ONLINE')).toBeTruthy()
  })
  expect(within(pill).queryByText('SYSTEM UNAVAILABLE')).toBeNull()
  view.unmount()
})
