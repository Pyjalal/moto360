import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import { JudgeChallenge } from './JudgeChallenge'

afterEach(() => { cleanup(); localStorage.clear(); vi.unstubAllGlobals() })

test('highlights the real challenge control and resumes at the exited step', () => {
  localStorage.setItem('moto360-judge-challenge', JSON.stringify({ index: 4, open: true }))
  render(<><JudgeChallenge path="/safety-lab" /><button id="scenario-adjustments">Existing control</button></>)
  const panel = screen.getByRole('region', { name: 'Guided Judge Challenge' })
  expect(within(panel).getByRole('heading', { name: 'Challenge' })).toBeTruthy()
  expect(screen.getByRole('button', { name: 'Existing control' }).classList.contains('judge-target')).toBe(true)
  fireEvent.click(within(panel).getByRole('button', { name: 'Exit challenge' }))
  expect(screen.getByRole('button', { name: 'Existing control' }).classList.contains('judge-target')).toBe(false)
  fireEvent.click(screen.getByRole('button', { name: 'Resume challenge' }))
  expect(within(panel).getByRole('heading', { name: 'Challenge' })).toBeTruthy()
})

test('Break reads the display availability from the backend', async () => {
  localStorage.setItem('moto360-judge-challenge', JSON.stringify({ index: 5, open: true }))
  const fetchDisplay = vi.fn(async () => ({ ok: true, json: async () => ({ state: 'unavailable', warning: null }) }))
  vi.stubGlobal('fetch', fetchDisplay)
  render(<><JudgeChallenge path="/" /><button id="stop-vision">Stop</button></>)
  expect(await screen.findByText('Roadside display: SYSTEM UNAVAILABLE')).toBeTruthy()
  expect(fetchDisplay).toHaveBeenCalledWith(expect.stringContaining('/warning/display-state'), expect.anything())
})
