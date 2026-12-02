import { webApi } from '@/core/api/webRequest'

import type { MadeItemLearnedEstimatesResponse } from '../types/learnedEstimates'

export async function getMadeItemLearnedEstimates(
  madeItemId: number,
): Promise<MadeItemLearnedEstimatesResponse> {
  return webApi.get('/learned-estimates/made-items/{made_item_id}', {
    path: { made_item_id: madeItemId },
  })
}
