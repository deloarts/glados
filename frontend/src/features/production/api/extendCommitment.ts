import { webApi } from '@/core/api/webRequest'

import type {
  ExtendCommitmentRequest,
  ExtendCommitmentResponse,
} from '../types/scheduleBoardResponse'

// Commits every open order that starts before the committed horizon ends;
// `redate` also moves every committed order's day to its forecast day.
export async function extendCommitment(
  payload: ExtendCommitmentRequest,
): Promise<ExtendCommitmentResponse> {
  return webApi.post('/production-schedule/commitments/extend', { body: payload })
}
