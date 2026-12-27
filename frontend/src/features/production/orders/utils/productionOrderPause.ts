import type { ProductionOrderResponse } from '../../types/productionOrdersResponse'

type Interruption = NonNullable<ProductionOrderResponse['interruptions']>[number]

/** The pause an order is in right now, the one not resumed yet, if any. */
export function currentPause(
  order: Pick<ProductionOrderResponse, 'status' | 'interruptions'>,
): Interruption | null {
  if (order.status !== 'paused') return null
  const open = (order.interruptions ?? []).filter((i) => !i.resumed_at)
  return open.length > 0 ? open[open.length - 1]! : null
}
