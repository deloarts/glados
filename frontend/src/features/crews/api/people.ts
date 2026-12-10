import { webApi } from '@/core/api/webRequest'

import type {
  AbsenceFilterParams,
  PersonAbsenceRequest,
  PersonAbsenceResponse,
  PersonPlanningRequest,
  PersonResponse,
  PersonShiftExceptionRequest,
  PersonShiftExceptionResponse,
  PersonShiftWeekRequest,
  ShiftExceptionFilterParams,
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

export async function getShiftExceptions(
  params: ShiftExceptionFilterParams,
): Promise<PersonShiftExceptionResponse[]> {
  return webApi.get('/crew-people/shift-exceptions', { query: params })
}

/** Enters the shift exception on its day, or changes the one already there. */
export async function saveShiftException(
  userId: number,
  payload: PersonShiftExceptionRequest,
): Promise<PersonShiftExceptionResponse> {
  return webApi.put('/crew-people/{user_id}/shift-exceptions', {
    path: { user_id: userId },
    body: payload,
  })
}

/**
 * Sets one shift on every day of a week on which it has hours, keeping the
 * extra minutes stored on those days. Answers the exceptions of that week.
 */
export async function saveShiftWeek(
  userId: number,
  payload: PersonShiftWeekRequest,
): Promise<PersonShiftExceptionResponse[]> {
  return webApi.put('/crew-people/{user_id}/shift-exceptions/week', {
    path: { user_id: userId },
    body: payload,
  })
}

export async function deleteShiftException(exceptionId: number): Promise<void> {
  await webApi.delete('/crew-people/shift-exceptions/{exception_id}', {
    path: { exception_id: exceptionId },
  })
}

/** Every user group with its members, readable by every signed-in user. */
export async function getUserGroups(): Promise<UserGroupResponse[]> {
  return webApi.get('/user-groups/')
}
