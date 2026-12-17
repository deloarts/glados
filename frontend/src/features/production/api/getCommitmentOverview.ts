import { webApi } from '@/core/api/webRequest'

import type { CommitmentOverviewResponse } from '../types/scheduleBoardResponse'

export async function getCommitmentOverview(): Promise<CommitmentOverviewResponse> {
  return webApi.get('/production-schedule/commitments')
}
