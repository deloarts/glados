import type { Schemas } from '@/core/api/generated'
import type { QueryOf } from '@/core/api/webRequest'

export type CrewResponse = Schemas['CrewResponse']
export type CrewMemberResponse = Schemas['CrewMemberResponse']
export type CrewSaveRequest = Schemas['CrewSaveRequest']
export type CrewFilterParams = QueryOf<'/crews'>

export type ShiftResponse = Schemas['ShiftResponse']
export type ShiftSaveRequest = Schemas['ShiftSaveRequest']
export type ShiftFilterParams = QueryOf<'/shifts'>

export type PersonResponse = Schemas['PersonResponse']
export type PersonPlanningRequest = Schemas['PersonPlanningRequest']
export type PersonAbsenceResponse = Schemas['PersonAbsenceResponse']
export type PersonAbsenceRequest = Schemas['PersonAbsenceRequest']
export type AbsenceFilterParams = QueryOf<'/crew-people/absences'>
export type PersonShiftExceptionResponse = Schemas['PersonShiftExceptionResponse']
export type PersonShiftExceptionRequest = Schemas['PersonShiftExceptionRequest']
export type PersonShiftWeekRequest = Schemas['PersonShiftWeekRequest']
export type ShiftExceptionFilterParams = QueryOf<'/crew-people/shift-exceptions'>

export type UserGroupResponse = Schemas['UserGroupResponse']
