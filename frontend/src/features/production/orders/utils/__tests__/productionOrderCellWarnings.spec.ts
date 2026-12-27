import { describe, it, expect } from 'vitest'

import { makeProductionOrderResponse } from '@/test-utils/factories/productionOrder'
import { orderCellWarnings } from '../productionOrderCellWarnings'

function keys(...args: Parameters<typeof orderCellWarnings>): string[] {
  return orderCellWarnings(...args).map((w) => w.key)
}

describe('orderCellWarnings', () => {
  it('puts each conflict in the column it concerns', () => {
    const order = makeProductionOrderResponse({
      conflicts: ['estimate_from_time_budget', 'past_target_date', 'window_overlap', 'machine_down'],
    })

    expect(keys(order, 'estimated', false)).toEqual(['estimate_from_time_budget'])
    expect(keys(order, 'plannedEnd', false)).toEqual(['past_target_date'])
    expect(keys(order, 'plannedStart', false)).toEqual(['window_overlap'])
    expect(keys(order, 'work', false)).toEqual(['machine_down'])
    expect(keys(order, 'process', false)).toEqual([])
  })

  it('lists the raw material and release flags as readiness reasons', () => {
    const order = makeProductionOrderResponse({
      waiting_on_raw_material: true,
      lot_released: false,
      conflicts: ['waiting_on_predecessor'],
    })

    expect(keys(order, 'state', false)).toEqual([
      'not_released',
      'waiting_on_predecessor',
      'waiting_on_material',
    ])
  })

  it('names a missing raw material once when the order and the schedule both report it', () => {
    const order = makeProductionOrderResponse({
      waiting_on_raw_material: true,
      conflicts: ['waiting_on_material'],
    })

    expect(keys(order, 'state', false)).toEqual(['waiting_on_material'])
  })

  it('drops the missing machine for manual and inspection work', () => {
    const order = makeProductionOrderResponse({ conflicts: ['no_machine_assigned'] })

    expect(keys(order, 'work', false)).toEqual(['no_machine_assigned'])
    expect(keys(order, 'work', true)).toEqual([])
  })

  it('flags a running order past its planned end as overrun', () => {
    const now = new Date('2026-12-10T12:00:00Z')
    const running = makeProductionOrderResponse({
      status: 'in_progress',
      planned_end: '2026-12-10T08:00:00Z',
    })
    const queued = makeProductionOrderResponse({ status: 'queued', planned_end: '2026-12-10T08:00:00Z' })

    expect(keys(running, 'plannedEnd', false, now)).toEqual(['overrun'])
    expect(keys(queued, 'plannedEnd', false, now)).toEqual([])
  })
})
