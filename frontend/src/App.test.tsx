import { render, screen, cleanup } from '@testing-library/react'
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

test('each non-live workspace route shows unavailable state', () => {
  for (const [path, name] of [['/safety-lab', 'Safety Lab'], ['/insights', 'Insights']] as const) {
    window.history.pushState({}, '', path)
    const view = render(<App />)
    expect(screen.getByRole('heading', { name })).toBeTruthy()
    expect(screen.getByText('SYSTEM UNAVAILABLE')).toBeTruthy()
    view.unmount()
  }
})

test('connectivity route renders the connectivity dashboard', () => {
  window.history.pushState({}, '', '/connectivity')
  const view = render(<App />)
  expect(screen.getByRole('heading', { name: 'Connectivity' })).toBeTruthy()
  view.unmount()
})

test('roadside display route renders full-screen display', () => {
  window.history.pushState({}, '', '/roadside-display')
  const view = render(<App />)
  expect(screen.getByLabelText('Roadside warning display')).toBeTruthy()
  view.unmount()
})

test('incidents route renders operator workflow', () => {
  window.history.pushState({}, '', '/incidents')
  const view = render(<App />)
  expect(screen.getByRole('heading', { name: 'Operator Workflow' })).toBeTruthy()
  view.unmount()
})

test('live intelligence route shows the vision controls and initial unavailable state', () => {
  window.history.pushState({}, '', '/')
  const view = render(<App />)
  expect(screen.getByRole('heading', { name: 'Live Intelligence' })).toBeTruthy()
  expect(screen.getAllByText('SYSTEM UNAVAILABLE').length).toBeGreaterThanOrEqual(1)
  expect(screen.getByLabelText('Video source (MP4 path or RTSP URL)')).toBeTruthy()
  view.unmount()
})

test('sites route shows the junction studio calibration controls', () => {
  window.history.pushState({}, '', '/sites')
  const view = render(<App />)
  expect(screen.getByRole('heading', { name: 'Sites' })).toBeTruthy()
  expect(screen.getByRole('heading', { name: 'Calibration' })).toBeTruthy()
  view.unmount()
})

test('live intelligence route shows page not found for unknown paths', () => {
  window.history.pushState({}, '', '/unknown')
  const view = render(<App />)
  expect(screen.getByRole('heading', { name: 'Page not found' })).toBeTruthy()
  view.unmount()
})
