import { describe, it, expect } from 'vitest'

import { orderRejectedAndScrap } from '../productionOrderPieces'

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

describe('orderRejectedAndScrap', () => {
  it('sums the rejected and scrapped pieces of every completion', () => {
    expect(
      orderRejectedAndScrap({
        completions: [
          completion({ id: 1, quantity_rejected: 2, quantity_scrap: 1 }),
          completion({ id: 2, quantity_rejected: 1 }),
        ],
      }),
    ).toEqual({ rejected: 3, scrap: 1 })
  })

  it('leaves out a reversed completion and its reversal', () => {
    expect(
      orderRejectedAndScrap({
        completions: [
          completion({ id: 1, quantity_rejected: 2 }),
          completion({ id: 2, quantity: -1, quantity_rejected: 0, reverses_completion_id: 1 }),
          completion({ id: 3, quantity_scrap: 4 }),
        ],
      }),
    ).toEqual({ rejected: 0, scrap: 4 })
  })
})
