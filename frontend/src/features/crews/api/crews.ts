import { webApi } from '@/core/api/webRequest'
import type { PageResponse } from '@/core/api/types'
import type { ListPlaceTarget } from '@/shared/types/listOrder'

import type { CrewFilterParams, CrewResponse, CrewSaveRequest } from '../types/crewTypes'

export async function getCrews(params?: CrewFilterParams): Promise<PageResponse<CrewResponse>> {
  return webApi.get('/crews/', { query: params })
}

export async function createCrew(payload: CrewSaveRequest): Promise<CrewResponse> {
  return webApi.post('/crews/', { body: payload })
}

/** A full update: every field replaces the stored one. */
export async function updateCrew(crewId: number, payload: CrewSaveRequest): Promise<CrewResponse> {
  return webApi.put('/crews/{crew_id}', { path: { crew_id: crewId }, body: payload })
}

export async function archiveCrew(crewId: number): Promise<CrewResponse> {
  return webApi.post('/crews/{crew_id}/archive', { path: { crew_id: crewId } })
}

export async function restoreCrew(crewId: number): Promise<CrewResponse> {
  return webApi.post('/crews/{crew_id}/restore', { path: { crew_id: crewId } })
}

/** Puts the crew next to another one, as dragging its row does. */
export async function placeCrew(crewId: number, target: ListPlaceTarget): Promise<void> {
  await webApi.post('/crews/{crew_id}/place', { path: { crew_id: crewId }, body: target })
}
