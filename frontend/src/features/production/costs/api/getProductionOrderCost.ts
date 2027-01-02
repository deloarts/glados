import { webApi } from '@/core/api/webRequest'

import type { ProductionOrderCostResponse } from '../types/productionCosts'

// What a completed order cost, or what an open one is expected to cost at
// today's rates. Needs read:costs.
export async function getProductionOrderCost(
  orderId: number,
): Promise<ProductionOrderCostResponse> {
  return webApi.get('/production-costs/production-orders/{order_id}', {
    path: { order_id: orderId },
  })
}
