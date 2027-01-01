import { describe, expect, it } from 'vitest'

import { buildTodoTasks } from '../buildTodoTasks'
import { formatISODate } from '@/core/utils/dates'
import { Permission } from '@/core/auth/permissions'
import type { OrderResponse } from '@/features/orders'
import type { ProductionOrderResponse } from '@/features/production'
import type { TodoLotSourceResponse } from '../../types/todoSourcesResponse'
import type { LotPromiseResponse } from '@/shared/promise'

const NOW = new Date(2026, 2, 2)

const EMPTY = {
  orders: [] as OrderResponse[],
  boughtDemands: [],
  madeDemands: [],
  sourceDemands: [],
  productionOrders: [] as ProductionOrderResponse[],
  productionSchedule: new Map(),
  lots: [] as TodoLotSourceResponse[],
  madeItemLabel: (partNumber: string, revision: string) => `${partNumber}:${revision}`,
  now: NOW,
}

function promise(overrides: Partial<LotPromiseResponse>): LotPromiseResponse {
  return {
    status: 'red',
    reason: 'queue',
    deciding_position_id: 1,
    estimated: false,
    assumed: false,
    forecast_finish: '2026-03-06T11:00:00Z',
    target_date: '2026-03-04',
    status_since: '2026-03-02T08:00:00Z',
    pending_status: null,
    frozen: false,
    ...overrides,
  }
}

function lotWith(overrides: Record<string, unknown>): TodoLotSourceResponse {
  return {
    id: 4,
    lot_number: 'LOT-4',
    status: 'planned',
    priority: 'normal',
    quantity: 1,
    made_item_part_number: 'P-4',
    required_delivery_date: null,
    source_approval_status: 'not_required',
    ...overrides,
  } as unknown as TodoLotSourceResponse
}

describe('buildTodoTasks - promise_red_lot', () => {
  it('a planned lot with a red promise is a blocker for the planners', () => {
    const tasks = buildTodoTasks({ ...EMPTY, lots: [lotWith({ promise: promise({}) })] })

    const red = tasks.filter((t) => t.kind === 'promise_red_lot')
    expect(red).toHaveLength(1)
    const task = red[0]!
    expect(task.permission).toBe(Permission.WRITE_PRODUCTION_PLAN)
    expect(task.bucket).toBe('blockers')
    expect(task.category).toBe('planning')
    expect(task.subtitleParams).toMatchObject({
      target: formatISODate('2026-03-04'),
      finish: formatISODate('2026-03-06T11:00:00Z'),
    })
  })

  it('a yellow or frozen promise gives no task', () => {
    const tasks = buildTodoTasks({
      ...EMPTY,
      lots: [
        lotWith({ id: 4, promise: promise({ status: 'yellow' }) }),
        lotWith({ id: 5, promise: promise({ frozen: true }) }),
      ],
    })

    expect(tasks.filter((t) => t.kind === 'promise_red_lot')).toHaveLength(0)
  })
})
