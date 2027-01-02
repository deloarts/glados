import { webApi } from '@/core/api/webRequest'

import type { ExpectedMadeItemCostResponse } from '../types/productionCosts'

// What a lot of `quantity` pieces would cost if it were made today. Needs
// read:costs.
export async function getExpectedMadeItemCost(
  madeItemId: number,
  quantity: number,
): Promise<ExpectedMadeItemCostResponse> {
  return webApi.get('/production-costs/made-items/{made_item_id}/expected', {
    path: { made_item_id: madeItemId },
    query: { quantity },
  })
}
