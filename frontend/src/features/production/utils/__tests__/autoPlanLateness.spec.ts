import { describe, it, expect } from 'vitest'

import { becomesLate, lotsTurningLate } from '../autoPlanLateness'

import type { AutoPlanOrderDiffResponse, PromiseChangeResponse } from '../../types/scheduleBoardResponse'

function lot(number: string, before: PromiseChangeResponse['before_status'], after: PromiseChangeResponse['after_status']): PromiseChangeResponse {
  return {
    id: 1,
    number,
    target_date: '2026-12-20',
    before_status: before,
    before_finish: null,
    after_status: after,
    after_finish: null,
    project_number: null,
    turns: before !== after,
  }
}

function row(lotNumber: string, conflicts: AutoPlanOrderDiffResponse['conflicts']): AutoPlanOrderDiffResponse {
  return {
    order_id: 1,
    production_order_number: 'PO-1',
    lot_number: lotNumber,
    made_item_part_number: 'PN-1',
    made_item_revision: 'A',
    before_machine_id: null,
    after_machine_id: null,
    before_machine_pool_id: null,
    after_machine_pool_id: null,
    before_queue_sequence: 1,
    after_queue_sequence: 1,
    before_planned_start: null,
    before_planned_end: null,
    after_planned_start: null,
    after_planned_end: null,
    conflicts,
  }
}

describe('lotsTurningLate', () => {
  it('names only the lots the draft turns red', () => {
    const late = lotsTurningLate([
      lot('LOT-1', 'green', 'red'),
      lot('LOT-2', null, 'red'),
      lot('LOT-3', 'red', 'red'),
      lot('LOT-4', 'green', 'yellow'),
    ])

    expect([...late]).toEqual(['LOT-1', 'LOT-2'])
  })
})

describe('becomesLate', () => {
  const late = new Set(['LOT-1'])

  it('holds for an order past its target date whose lot the draft turns red', () => {
    expect(becomesLate(row('LOT-1', ['past_target_date']), late)).toBe(true)
  })

  it('does not hold for an order whose lot was late before the run', () => {
    expect(becomesLate(row('LOT-2', ['past_target_date']), late)).toBe(false)
  })

  it('does not hold for an order of a lot turning red that ends in time itself', () => {
    expect(becomesLate(row('LOT-1', ['waiting_on_material']), late)).toBe(false)
  })
})
