import { toLocalDayStart } from '@/core/utils/dates'
import { runningSince } from '../../utils/runningSince'

import type { ProductionOrderResponse } from '../../types/productionOrdersResponse'

type LatenessFields = Pick<
  ProductionOrderResponse,
  'status' | 'planned_start' | 'actual_start' | 'interruptions'
>

/**
 * Whether the order is late, by the rule of the queue board's Overdue group
 * that the server sorts and filters by as well. A queued order is late once
 * its planned start lies before today. A paused order is late once it last
 * began running before today, or, never started, once its planned start
 * did. Running and finished orders and queued orders without a date are
 * never late. `todayStart` is `todayStart()` from the date utils, local
 * midnight on the tenant's today, so a moment is compared by the tenant's day
 * it falls on.
 */
export function isProductionOrderLate(order: LatenessFields, todayStart: Date): boolean {
  if (order.status === 'queued') {
    return order.planned_start !== null && isBefore(order.planned_start, todayStart)
  }
  if (order.status === 'paused') {
    const since = runningSince(order)
    if (since) return isBefore(since.toISOString(), todayStart)
    return order.planned_start !== null && isBefore(order.planned_start, todayStart)
  }
  return false
}

function isBefore(timestamp: string, todayStart: Date): boolean {
  return toLocalDayStart(timestamp).getTime() < todayStart.getTime()
}
