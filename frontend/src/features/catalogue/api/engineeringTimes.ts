import { webApi } from '@/core/api/webRequest'

import type {
  EngineeringTimeCreateRequest,
  EngineeringTimeResponse,
  EngineeringTimeUpdateRequest,
} from '../types/engineeringTime'

// The entries of one made item revision, newest day first.
export async function getEngineeringTimes(madeItemId: number): Promise<EngineeringTimeResponse[]> {
  return webApi.get('/engineering-times/', { query: { made_item_id: madeItemId } })
}

export async function createEngineeringTime(
  payload: EngineeringTimeCreateRequest,
): Promise<EngineeringTimeResponse> {
  return webApi.post('/engineering-times/', { body: payload })
}

export async function updateEngineeringTime(
  entryId: number,
  payload: EngineeringTimeUpdateRequest,
): Promise<EngineeringTimeResponse> {
  return webApi.put('/engineering-times/{entry_id}', { path: { entry_id: entryId }, body: payload })
}

export async function deleteEngineeringTime(entryId: number): Promise<void> {
  await webApi.delete('/engineering-times/{entry_id}', { path: { entry_id: entryId } })
}
