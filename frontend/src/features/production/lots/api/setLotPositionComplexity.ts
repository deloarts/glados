import { webApi } from '@/core/api/webRequest'

import type { ManufacturingComplexity } from '../../types/productionOrdersResponse'
import type { LotPositionResponse } from '../../types/productionLotsResponse'

export async function setLotPositionComplexity(
  lotId: number,
  positionId: number,
  complexity: ManufacturingComplexity | null,
): Promise<LotPositionResponse> {
  // The steps are refined to the role union, see LotStepResponse.
  return webApi.put('/production-lots/{lot_id}/positions/{position_id}/expected-complexity', {
    path: { lot_id: lotId, position_id: positionId },
    body: { expected_complexity: complexity },
  }) as Promise<LotPositionResponse>
}
