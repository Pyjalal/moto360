import { render, screen, cleanup, waitFor } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import { OperatorWorkflow } from './OperatorWorkflow'

afterEach(cleanup)

const SAMPLE_INCIDENT = {
  incident_id: 'inc-1',
  warning_event_id: 'w-1',
  junction_id: 'MY-001',
  camera_id: 'CAM 01',
  risk_level: 'conflict',
  state: 'open',
  classification: null,
  owner: null,
  outcome: null,
  created_at: '2026-01-01T00:00:00+00:00',
  updated_at: '2026-01-01T00:00:00+00:00',
  ack_status: 'acknowledged',
  snapshot: { reasons: ['path overlap', 'arrival within 1.2s'] },
  audit_trail: [
    { id: 1, incident_id: 'inc-1', event_type: 'created', recorded_at: '2026-01-01T00:00:00+00:00', actor: null, detail: 'Incident created from conflict' },
  ],
}

function mockFetchImpl(responses: Record<string, unknown>) {
  const fn = vi.fn(async (url: string) => {
    const path = url.replace('http://localhost:8000', '')
    for (const [key, val] of Object.entries(responses)) {
      if (path === key || path.startsWith(key + '?')) {
        return { ok: true, json: async () => val }
      }
    }
    return { ok: false, json: async () => ({ detail: 'Not found' }) }
  })
  vi.stubGlobal('fetch', fn)
  return fn
}

test('renders heading and note about roadside caution', async () => {
  mockFetchImpl({ '/incidents?state=open': [] })
  render(<OperatorWorkflow />)
  expect(screen.getByRole('heading', { name: 'Operator Workflow' })).toBeTruthy()
  expect(screen.getByText(/roadside caution never waits/i)).toBeTruthy()
})

test('shows empty state when no incidents', async () => {
  mockFetchImpl({ '/incidents?state=open': [] })
  render(<OperatorWorkflow />)
  await waitFor(() => {
    expect(screen.getByText('No incidents in this view.')).toBeTruthy()
  })
})

test('shows a loading state while incidents are being fetched', () => {
  vi.stubGlobal('fetch', vi.fn(() => new Promise(() => {})))
  render(<OperatorWorkflow />)
  expect(screen.getByText('Loading incidents...')).toBeTruthy()
})

test('fails visible as unavailable when incidents cannot be loaded', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => {
    throw new TypeError('Failed to fetch')
  }))
  render(<OperatorWorkflow />)
  await waitFor(() => {
    expect(screen.getByText('SYSTEM UNAVAILABLE')).toBeTruthy()
    expect(screen.getByText(/could not be loaded/)).toBeTruthy()
  })
  // An unreachable backend must not look like an empty incident list.
  expect(screen.queryByText('No incidents in this view.')).toBeNull()
})

test('renders incident cards from API', async () => {
  mockFetchImpl({
    '/incidents?state=open': [SAMPLE_INCIDENT],
    '/incidents/inc-1': SAMPLE_INCIDENT,
  })
  render(<OperatorWorkflow />)
  await waitFor(() => {
    expect(screen.getByText('MY-001 / CAM 01')).toBeTruthy()
    expect(screen.getByText('ACK: acknowledged')).toBeTruthy()
  })
})

test('shows incident detail when card is clicked', async () => {
  mockFetchImpl({
    '/incidents?state=open': [SAMPLE_INCIDENT],
    '/incidents/inc-1': SAMPLE_INCIDENT,
  })
  render(<OperatorWorkflow />)
  await waitFor(() => {
    expect(screen.getByText('MY-001 / CAM 01')).toBeTruthy()
  })
  // Click the incident card.
  const card = screen.getByText('MY-001 / CAM 01').closest('button')
  card?.click()
  await waitFor(() => {
    expect(screen.getByText('path overlap')).toBeTruthy()
    expect(screen.getByText('Incident created from conflict')).toBeTruthy()
  })
})

test('shows classification buttons for open incidents', async () => {
  mockFetchImpl({
    '/incidents?state=open': [SAMPLE_INCIDENT],
    '/incidents/inc-1': SAMPLE_INCIDENT,
  })
  render(<OperatorWorkflow />)
  await waitFor(() => {
    expect(screen.getByText('MY-001 / CAM 01')).toBeTruthy()
  })
  const card = screen.getByText('MY-001 / CAM 01').closest('button')
  card?.click()
  await waitFor(() => {
    expect(screen.getByText('Actual Incident')).toBeTruthy()
    expect(screen.getByText('Near Miss')).toBeTruthy()
    expect(screen.getByText('False Alert')).toBeTruthy()
    expect(screen.getByText('Uncertain Evidence')).toBeTruthy()
  })
})

test('hides classification buttons for closed incidents', async () => {
  const closedIncident = { ...SAMPLE_INCIDENT, state: 'closed', outcome: 'Resolved' }
  mockFetchImpl({
    '/incidents?state=closed': [closedIncident],
    '/incidents/inc-1': closedIncident,
  })
  render(<OperatorWorkflow />)
  // Switch to closed filter.
  const closedButton = screen.getAllByText('Closed')[0]
  closedButton.click()
  await waitFor(() => {
    expect(screen.getByText('MY-001 / CAM 01')).toBeTruthy()
  })
  const card = screen.getByText('MY-001 / CAM 01').closest('button')
  card?.click()
  await waitFor(() => {
    expect(screen.queryByText('Classify')).toBeNull()
  })
})
