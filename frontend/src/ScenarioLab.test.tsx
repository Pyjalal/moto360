import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import { ScenarioLab } from './ScenarioLab'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

test('loads a recording and recalculates from changed vehicle controls', async () => {
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(null)
  const evaluate = vi.fn()
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const result = (data: unknown) => ({ ok: true, json: async () => data })
    if (url.endsWith('/simulation/scenarios')) return result([{ scenario_id: 'V02', description: 'Dangerous turn' }])
    if (url.endsWith('/scenario-lab/events')) return result([{ event_id: 'recording-1', event_type: 'scenario_recording', sequence: 1, recorded_at: '2026-01-01T00:00:00Z' }])
    if (url.endsWith('/junctions')) return result([])
    const options = JSON.parse(String(init?.body))
    evaluate(options)
    const changed = options.speed_factor === 0.2
    return result({
      title: 'Stored turn', synthetic: true, lanes: [], junction: { turning_zone: { polygon_metres: [] }, conflict_zone: { polygon_metres: [] } },
      tracks: [{ track_id: 1, class: 'motorcycle' }], forecast_horizon_s: 5, warning_at_s: null, warning_lead_s: null,
      frames: [{ t_s: 0, tracks: [], decision: { state: changed ? 'monitor' : 'conflict', reasons: ['Engine result'] }, time_to_conflict_s: changed ? null : 1.8 }],
    })
  }))
  render(<ScenarioLab />)
  await screen.findByRole('option', { name: /#1/ })
  fireEvent.change(screen.getByLabelText('Stored event'), { target: { value: 'recording-1' } })
  expect(await screen.findByText('Stored turn')).toBeTruthy()
  expect(screen.getByText('1.80 s')).toBeTruthy()
  fireEvent.change(screen.getByLabelText('Speed multiplier'), { target: { value: '0.2' } })
  expect(await screen.findByText('MONITOR')).toBeTruthy()
  expect(evaluate).toHaveBeenLastCalledWith(expect.objectContaining({ event_id: 'recording-1', speed_factor: 0.2, track_id: 1 }))
})
