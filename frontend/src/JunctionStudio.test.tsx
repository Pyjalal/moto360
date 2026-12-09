import { fireEvent, render, screen, cleanup, waitFor, within } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import { JunctionStudio } from './JunctionStudio'

afterEach(cleanup)

// jsdom does not load images, so the frame stays in its loading state unless a test fires an event.
const EMPTY = { ok: false, status: 404, json: async () => ({ detail: 'Not found' }) }

test('renders the calibration controls and an explicit frame loading state', () => {
  vi.stubGlobal('fetch', vi.fn(async () => EMPTY))
  render(<JunctionStudio />)
  expect(screen.getByRole('heading', { name: 'Sites' })).toBeTruthy()
  expect(screen.getByRole('heading', { name: 'Calibration' })).toBeTruthy()
  expect(screen.getByRole('heading', { name: 'Frame' })).toBeTruthy()
  expect(screen.getByText('Loading latest frame…')).toBeTruthy()
})

test('shows an explicit empty state before any calibration points are placed', () => {
  vi.stubGlobal('fetch', vi.fn(async () => EMPTY))
  render(<JunctionStudio />)
  expect(screen.getByText('No calibration points yet')).toBeTruthy()
})

test('shows an unavailable frame state when the vision pipeline returns no frame', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => EMPTY))
  render(<JunctionStudio />)
  fireEvent.error(screen.getByAltText('Calibration frame'))
  await waitFor(() => {
    expect(screen.getByText('Frame unavailable')).toBeTruthy()
  })
  expect(screen.queryByText('Loading latest frame…')).toBeNull()
})

test('reports a failed preset load as a visible error', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => {
    throw new TypeError('Failed to fetch')
  }))
  render(<JunctionStudio />)
  fireEvent.click(screen.getByRole('button', { name: 'Load T-junction preset' }))
  await waitFor(() => {
    expect(screen.getByRole('alert').textContent).toContain('Backend unreachable')
  })
})

test('keeps the system unavailable notice for the unlinked calibration', () => {
  vi.stubGlobal('fetch', vi.fn(async () => EMPTY))
  render(<JunctionStudio />)
  const notice = screen.getByLabelText('System status')
  expect(within(notice).getByText('SYSTEM UNAVAILABLE')).toBeTruthy()
})
