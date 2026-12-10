import { cleanup, render, screen, within } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import { PerformanceLab } from './PerformanceLab'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

test('uses backend denominators and shows missing measured delivery evidence', async () => {
  const count = { count: 4, total: 10 }
  const empty = { mean: null, samples: 0 }
  const model = {
    recall: count, conflict_state_recall: count, false_warnings: count,
    lead_time_s: { mean: 2.25, samples: 4 }, delivery_success: count,
    delivery_delay_ms: empty, expiry_count: 1, abstention: count,
  }
  const mode = { success: { count: 0, total: 0 }, expiry_count: 0, delivery_delay_ms: empty, trigger_to_ack_ms: empty }
  vi.stubGlobal('fetch', vi.fn(async () => ({
    ok: true,
    json: async () => ({
      controlled: {
        dataset: 'heldout.csv', dataset_sha256: 'digest', cases: [],
        case_counts: { dangerous: 10, normal_safe: 10, visibility_failure: 5, connectivity_failure: 5 },
        models: { A: model, B: model, C: model }, sensing: { detection: count, track_continuity: count },
        position_error_m: empty,
      },
      recorded_transport: { modes: { local: mode, relay: mode } },
    }),
  })))
  render(<PerformanceLab />)
  const table = await screen.findByRole('table', { name: 'Controlled prediction and delivery comparison' })
  const recall = within(table).getByRole('row', { name: /Warning recall/ })
  expect(within(recall).getAllByText('4 / 10')).toHaveLength(3)
  expect(screen.getByText('No connectivity measurements recorded')).toBeTruthy()
  expect(screen.getByRole('link', { name: 'Export raw evidence' }).getAttribute('href')).toContain('include_evidence=true')
})
