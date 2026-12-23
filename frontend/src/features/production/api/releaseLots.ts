import { webApi } from '@/core/api/webRequest'

import type {
  ReleaseCandidateResponse,
  ReleaseLotsRequest,
  ReleaseLotsResponse,
} from '../types/scheduleBoardResponse'

// The open lots not yet released to the floor, with their material and
// forecast start, for the planner to pick from.
export async function getReleaseCandidates(): Promise<ReleaseCandidateResponse[]> {
  return webApi.get('/production-schedule/releases')
}

// Releases the lots; their orders are committed with the next extension of
// the commitment.
export async function releaseLots(payload: ReleaseLotsRequest): Promise<ReleaseLotsResponse> {
  return webApi.post('/production-schedule/releases', { body: payload })
}
