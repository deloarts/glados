import { webApi } from '@/core/api/webRequest'

import type { LotCostResponse } from '../types/productionCosts'

// What a lot cost so far, with the expected cost of its open orders apart.
// Needs read:costs.
export async function getLotCost(lotId: number): Promise<LotCostResponse> {
  return webApi.get('/production-costs/lots/{lot_id}', { path: { lot_id: lotId } })
}
