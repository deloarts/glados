import { webApi } from '@/core/api/webRequest'

import type { ProductionOrderResponse } from '../types/productionOrdersResponse'

// Makes a committed order provisional again, so Auto-Plan may move it.
export async function uncommitProductionOrder(id: number): Promise<ProductionOrderResponse> {
  return webApi.delete('/production-orders/{production_order_id}/commitment', {
    path: { production_order_id: id },
  })
}
