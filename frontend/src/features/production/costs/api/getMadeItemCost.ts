import { webApi } from '@/core/api/webRequest'

import type { MadeItemCostResponse } from '../types/productionCosts'

// What one made item revision cost over its lots. Needs read:costs.
export async function getMadeItemCost(madeItemId: number): Promise<MadeItemCostResponse> {
  return webApi.get('/production-costs/made-items/{made_item_id}', {
    path: { made_item_id: madeItemId },
  })
}
