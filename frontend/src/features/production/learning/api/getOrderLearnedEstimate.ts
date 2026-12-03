import { webApi } from '@/core/api/webRequest'

import type { OrderLearnedEstimateResponse } from '../types/learnedEstimates'

export async function getOrderLearnedEstimate(
  orderId: number,
): Promise<OrderLearnedEstimateResponse> {
  return webApi.get('/learned-estimates/orders/{order_id}', { path: { order_id: orderId } })
}
