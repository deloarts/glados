import { webApi } from '@/core/api/webRequest'

import type {
  AbsenceFilterParams,
  PersonAbsenceRequest,
  PersonAbsenceResponse,
  PersonPlanningRequest,
  PersonResponse,
  UserGroupResponse,
} from '../types/crewTypes'

/** Every member of a crew that is not archived, by name. */
export async function getPeople(): Promise<PersonResponse[]> {
  return webApi.get('/crew-people/')
}

export async function updatePerson(
  userId: number,
  payload: PersonPlanningRequest,
): Promise<PersonResponse> {
  return webApi.put('/crew-people/{user_id}', { path: { user_id: userId }, body: payload })
}

export async function getAbsences(params: AbsenceFilterParams): Promise<PersonAbsenceResponse[]> {
  return webApi.get('/crew-people/absences', { query: params })
}

/** Enters the absence on its day, or changes the one already there. */
export async function saveAbsence(
  userId: number,
  payload: PersonAbsenceRequest,
): Promise<PersonAbsenceResponse> {
  return webApi.put('/crew-people/{user_id}/absences', {
    path: { user_id: userId },
    body: payload,
  })
}

export async function deleteAbsence(absenceId: number): Promise<void> {
  await webApi.delete('/crew-people/absences/{absence_id}', { path: { absence_id: absenceId } })
}

/** Every user group with its members, readable by every signed-in user. */
export async function getUserGroups(): Promise<UserGroupResponse[]> {
  return webApi.get('/user-groups/')
}
