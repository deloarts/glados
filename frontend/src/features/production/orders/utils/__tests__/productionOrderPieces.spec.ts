import { describe, it, expect } from 'vitest'

import { orderPieceLosses } from '../productionOrderPieces'

import type { ProductionOrderResponse } from '../../../types/productionOrdersResponse'

type Completion = ProductionOrderResponse['completions'][number]

function completion(overrides: Partial<Completion>): Completion {
  return {
    id: 1,
    production_order_id: 1,
    quantity: 1,
    quantity_accepted: 1,
    quantity_rejected: 0,
    quantity_scrap: 0,
    quantity_rework: 0,
    completion_date: '2026-12-01',
    note: null,
    operator_id: 1,
    operator: null,
    recorded_by_id: 1,
    recorded_by: null,
    created: '2026-12-01T08:00:00Z',
    ...overrides,
  } as Completion
}

describe('orderPieceLosses', () => {
  it('names a scrapped piece once, not as rejected too', () => {
    expect(
      orderPieceLosses({
        completions: [completion({ quantity_rejected: 1, quantity_scrap: 1 })],
      }),
    ).toEqual({ scrap: 1, rework: 0, undecided: 0 })
  })

  it('splits the rejected pieces of every completion', () => {
    expect(
      orderPieceLosses({
        completions: [
          completion({ id: 1, quantity_rejected: 3, quantity_scrap: 1, quantity_rework: 2 }),
          completion({ id: 2, quantity_rejected: 1 }),
        ],
      }),
    ).toEqual({ scrap: 1, rework: 2, undecided: 1 })
  })

  it('leaves out a reversed completion and its reversal', () => {
    expect(
      orderPieceLosses({
        completions: [
          completion({ id: 1, quantity_rejected: 2 }),
          completion({ id: 2, quantity: -1, quantity_rejected: 0, reverses_completion_id: 1 }),
          completion({ id: 3, quantity_rejected: 4, quantity_scrap: 4 }),
        ],
      }),
    ).toEqual({ scrap: 4, rework: 0, undecided: 0 })
  })
})
