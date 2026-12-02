import { webApi } from '@/core/api/webRequest'
import type { PageResponse } from '@/core/api/types'
import type { ListPlaceTarget } from '@/shared/types/listOrder'

import type { ShiftFilterParams, ShiftResponse, ShiftSaveRequest } from '../types/crewTypes'

export async function getShifts(params?: ShiftFilterParams): Promise<PageResponse<ShiftResponse>> {
  return webApi.get('/shifts/', { query: params })
}

export async function createShift(payload: ShiftSaveRequest): Promise<ShiftResponse> {
  return webApi.post('/shifts/', { body: payload })
}

export async function updateShift(
  shiftId: number,
  payload: ShiftSaveRequest,
): Promise<ShiftResponse> {
  return webApi.put('/shifts/{shift_id}', { path: { shift_id: shiftId }, body: payload })
}

export async function archiveShift(shiftId: number): Promise<ShiftResponse> {
  return webApi.post('/shifts/{shift_id}/archive', { path: { shift_id: shiftId } })
}

export async function restoreShift(shiftId: number): Promise<ShiftResponse> {
  return webApi.post('/shifts/{shift_id}/restore', { path: { shift_id: shiftId } })
}

export async function placeShift(shiftId: number, target: ListPlaceTarget): Promise<void> {
  await webApi.post('/shifts/{shift_id}/place', { path: { shift_id: shiftId }, body: target })
}
