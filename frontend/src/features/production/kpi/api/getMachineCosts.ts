import { webApi } from '@/core/api/webRequest'

import type { MachineCostsResponse } from '../../costs/types/productionCosts'
import type { ProductionKpiFilterParams } from '../types/productionKpiFilterParams'

// What the orders completed in the period cost, per machine and month.
// Needs read:costs.
export async function getMachineCosts(
  params: ProductionKpiFilterParams,
): Promise<MachineCostsResponse> {
  return webApi.get('/production-costs/machines', { query: params })
}
