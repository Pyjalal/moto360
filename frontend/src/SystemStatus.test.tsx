import { render, screen, cleanup, waitFor } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import { SystemStatusPill } from './SystemStatus'

afterEach(cleanup)

const okResponse = { ok: true, json: async () => ({ api_contract: 1, modules: { insights: { available: true }, camera: { available: true } } }) }

test('distinguishes a reachable process serving the wrong API', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false, status: 404 })))
  render(<SystemStatusPill />)
  expect(await screen.findByText('API MISMATCH')).toBeTruthy()
  expect(screen.getByText('Restart the backend from this checkout')).toBeTruthy()
})

test('starts in a checking state before the backend answers', async () => {
  let release: (value: unknown) => void = () => {}
  vi.stubGlobal('fetch', vi.fn(() => new Promise((resolve) => { release = resolve })))
  render(<SystemStatusPill />)
  expect(screen.getByText('CHECKING')).toBeTruthy()
  release(okResponse)
  await waitFor(() => {
    expect(screen.getByText('ONLINE')).toBeTruthy()
  })
})

test('shows ONLINE when the health endpoint reports ok', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => okResponse))
  render(<SystemStatusPill />)
  await waitFor(() => {
    expect(screen.getByText('ONLINE')).toBeTruthy()
    expect(screen.getByText('Backend reachable')).toBeTruthy()
  })
})

test('shows SYSTEM UNAVAILABLE when the backend cannot be reached', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => {
    throw new TypeError('Failed to fetch')
  }))
  render(<SystemStatusPill />)
  await waitFor(() => {
    expect(screen.getByText('SYSTEM UNAVAILABLE')).toBeTruthy()
    expect(screen.getByText('Backend unreachable')).toBeTruthy()
  })
})

test('shows SYSTEM UNAVAILABLE when the health payload is not ok', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false, json: async () => ({}) })))
  render(<SystemStatusPill />)
  await waitFor(() => {
    expect(screen.getByText('SYSTEM UNAVAILABLE')).toBeTruthy()
  })
})

test('keeps polling and recovers when the backend comes back', async () => {
  let reachable = false
  vi.stubGlobal('fetch', vi.fn(async () => {
    if (!reachable) throw new TypeError('Failed to fetch')
    return okResponse
  }))
  render(<SystemStatusPill pollIntervalMs={20} />)
  await waitFor(() => {
    expect(screen.getByText('SYSTEM UNAVAILABLE')).toBeTruthy()
  })
  reachable = true
  await waitFor(() => {
    expect(screen.getByText('ONLINE')).toBeTruthy()
  })
})

test('reverts to SYSTEM UNAVAILABLE when the backend drops', async () => {
  let reachable = true
  vi.stubGlobal('fetch', vi.fn(async () => {
    if (!reachable) throw new TypeError('Failed to fetch')
    return okResponse
  }))
  render(<SystemStatusPill pollIntervalMs={20} />)
  await waitFor(() => {
    expect(screen.getByText('ONLINE')).toBeTruthy()
  })
  reachable = false
  await waitFor(() => {
    expect(screen.getByText('SYSTEM UNAVAILABLE')).toBeTruthy()
  })
})
