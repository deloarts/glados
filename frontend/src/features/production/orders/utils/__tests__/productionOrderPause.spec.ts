import { describe, it, expect } from 'vitest'

import { makeProductionOrderResponse } from '@/test-utils/factories/productionOrder'
import { currentPause } from '../productionOrderPause'

import type { ProductionOrderResponse } from '../../../types/productionOrdersResponse'

type Interruption = ProductionOrderResponse['interruptions'][number]

function pause(overrides: Partial<Interruption>): Interruption {
  return {
    paused_at: '2026-12-02T08:00:00Z',
    resumed_at: null,
    reason: 'manual',
    pause_cause: null,
    paused_operator_id: null,
    ...overrides,
  }
}

describe('currentPause', () => {
  it('finds the pause a paused order is still in', () => {
    const order = makeProductionOrderResponse({
      status: 'paused',
      interruptions: [
        pause({ paused_at: '2026-12-01T08:00:00Z', resumed_at: '2026-12-01T09:00:00Z' }),
        pause({ pause_cause: 'machine_fault' }),
      ],
    })

    expect(currentPause(order)?.pause_cause).toBe('machine_fault')
  })

  it('finds nothing for an order that is not paused', () => {
    const order = makeProductionOrderResponse({
      status: 'in_progress',
      interruptions: [pause({})],
    })

    expect(currentPause(order)).toBeNull()
  })
})
