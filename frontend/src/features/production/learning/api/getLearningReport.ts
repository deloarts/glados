import { webApi } from '@/core/api/webRequest'

import type { LearningReportResponse } from '../types/learnedEstimates'

export async function getLearningReport(): Promise<LearningReportResponse> {
  return webApi.get('/learned-estimates/report')
}
