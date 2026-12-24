import { webApi } from '@/core/api/webRequest'

import type { SetExpectedSetupRequest } from '../types/productionOrdersRequest'
import type { ProductionOrderResponse } from '../types/productionOrdersResponse'

// Enters, or with null clears, the setup expected for a queued order's run.
export async function setExpectedSetup(
  id: number,
  payload: SetExpectedSetupRequest,
): Promise<ProductionOrderResponse> {
  return webApi.put('/production-orders/{production_order_id}/expected-setup', {
    path: { production_order_id: id },
    body: payload,
  })
}
