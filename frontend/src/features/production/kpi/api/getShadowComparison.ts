import { webApi } from '@/core/api/webRequest'

import type { ShadowComparisonResponse } from '../types/shadowComparison'

export async function getShadowComparison(): Promise<ShadowComparisonResponse> {
  return webApi.get('/production-schedule/shadow-comparison')
}
