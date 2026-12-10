import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import { InterventionLab } from './InterventionLab'

afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.restoreAllMocks() })

test('requires signal feasibility and presents returned comparison and export', async () => {
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(null)
  const replay = {
    title: 'Controlled turn', synthetic: true, lanes: [], tracks: [],
    junction: { conflict_zone: { polygon_metres: [] }, turning_zone: { polygon_metres: [] } },
    forecast_horizon_s: 5, warning_at_s: 0, warning_lead_s: null,
    frames: [{ t_s: 0, tracks: [], decision: { state: 'monitor', reasons: [] }, time_to_conflict_s: null }],
  }
  const fetchCompare = vi.fn(async () => ({ ok: true, json: async () => ({
    original: replay, alternative: replay,
    outcomes: { original: { conflict_episodes: 1, warning_lead_s: 1.8 }, alternative: { conflict_episodes: 0, warning_lead_s: null }, turning_vehicle_delay_s: 2.6 },
    assumptions: { model_action: { applied: true } },
    approval: 'Engineer review required', limitations: ['Simulated outcomes do not prove real crashes were avoided.'],
  }) }))
  vi.stubGlobal('fetch', fetchCompare)
  render(<InterventionLab source={{ scenario_id: 'V02' }} tracks={[{ track_id: 2, class: 'car' }]} />)
  fireEvent.change(screen.getByLabelText('Intervention'), { target: { value: 'protected_phase' } })
  const compare = screen.getByRole('button', { name: 'Compare outcomes' }) as HTMLButtonElement
  expect(compare.disabled).toBe(true)
  fireEvent.click(screen.getByLabelText('Feasible design identified'))
  fireEvent.click(screen.getByLabelText('Signalised junction'))
  fireEvent.click(compare)
  const table = await screen.findByRole('table', { name: 'Intervention outcomes' })
  expect(within(table).getByText('2.60 s')).toBeTruthy()
  expect(screen.getByRole('button', { name: 'Export intervention report' })).toBeTruthy()
  expect(fetchCompare).toHaveBeenCalledWith(expect.stringContaining('/intervention-lab/compare'), expect.objectContaining({
    body: expect.stringContaining('"intervention":"protected_phase"'),
  }))
})
