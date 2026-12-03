import { webApi } from '@/core/api/webRequest'

import type { LotLearnedEstimatesResponse } from '../types/learnedEstimates'

export async function getLotLearnedEstimates(lotId: number): Promise<LotLearnedEstimatesResponse> {
  return webApi.get('/learned-estimates/lots/{lot_id}', { path: { lot_id: lotId } })
}
