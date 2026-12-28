import { describe, it, expect } from 'vitest'

import { makeProductionOrderResponse } from '@/test-utils/factories/productionOrder'
import { isProductionOrderLate } from '../productionOrderLateness'

import type { ProductionOrderResponse } from '../../../types/productionOrdersResponse'

// The list marks an order late by the queue board's Overdue rule, the same
// rule the server sorts and filters by. Days are the tenant's, which the
// specs run in UTC.
const TODAY = new Date(2026, 6, 15)
const YESTERDAY = '2026-07-14T10:00:00Z'
const TODAY_MORNING = '2026-07-15T06:00:00Z'
const TOMORROW = '2026-07-16T06:00:00Z'

function order(overrides: Partial<ProductionOrderResponse>): ProductionOrderResponse {
  return makeProductionOrderResponse({ planned_start: null, actual_start: null, ...overrides })
}

function interruption(resumedAt: string | null): ProductionOrderResponse['interruptions'][number] {
  return {
    paused_at: '2026-07-14T11:00:00Z',
    resumed_at: resumedAt,
    reason: 'manual',
    paused_operator_id: null,
    pause_cause: null,
  }
}

describe('isProductionOrderLate', () => {
  it('marks a queued order planned before today, not one planned today or later', () => {
    expect(isProductionOrderLate(order({ planned_start: YESTERDAY }), TODAY)).toBe(true)
    expect(isProductionOrderLate(order({ planned_start: TODAY_MORNING }), TODAY)).toBe(false)
    expect(isProductionOrderLate(order({ planned_start: TOMORROW }), TODAY)).toBe(false)
  })

  it('never marks a queued order without a date', () => {
    expect(isProductionOrderLate(order({}), TODAY)).toBe(false)
  })

  it('marks a paused order that last ran before today', () => {
    const paused = order({ status: 'paused', planned_start: TOMORROW, actual_start: YESTERDAY })

    expect(isProductionOrderLate(paused, TODAY)).toBe(true)
  })

  it('does not mark a paused order resumed today and paused again', () => {
    const paused = order({
      status: 'paused',
      planned_start: YESTERDAY,
      actual_start: YESTERDAY,
      interruptions: [interruption(TODAY_MORNING), interruption(null)],
    })

    expect(isProductionOrderLate(paused, TODAY)).toBe(false)
  })

  it('falls back to the planned start for a paused order that never started', () => {
    expect(isProductionOrderLate(order({ status: 'paused', planned_start: YESTERDAY }), TODAY)).toBe(
      true,
    )
  })

  it('never marks running or finished orders', () => {
    for (const status of ['in_progress', 'completed', 'canceled'] as const) {
      const old = order({ status, planned_start: YESTERDAY, actual_start: YESTERDAY })
      expect(isProductionOrderLate(old, TODAY)).toBe(false)
    }
  })
})
