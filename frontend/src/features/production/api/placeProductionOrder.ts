import { webApi } from '@/core/api/webRequest'

import type { PlaceProductionOrderRequest } from '../types/productionOrdersRequest'
import type { ProductionOrderResponse } from '../types/productionOrdersResponse'

// Places an order where it was dropped on the planning board: on a machine or
// the manual lane with a day it is pinned and committed for that day, on a
// pool without one it goes back to the scheduler.
export async function placeProductionOrder(
  productionOrderId: number,
  payload: PlaceProductionOrderRequest,
): Promise<ProductionOrderResponse> {
  return webApi.put('/production-orders/{production_order_id}/placement', {
    path: { production_order_id: productionOrderId },
    body: payload,
  })
}
