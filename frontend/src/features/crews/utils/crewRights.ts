import { Permission } from '@/core/auth/permissions'

import type { CrewResponse, PersonResponse } from '../types/crewTypes'

// Who may change what of a crew and its people, as the backend's crew rules
// decide it: write:crews changes everything; write:crew_capacity lets the
// lead of a crew change its members who are not leads, and the default
// shift and absences of its members. The checks here only drive what the
// page offers, the backend decides.

type HasPermission = (permission: string) => boolean

export function canManageCrews(has: HasPermission): boolean {
  return has(Permission.WRITE_CREWS)
}

export function leadsCrew(crew: CrewResponse, userId: number | null | undefined): boolean {
  return userId != null && crew.members.some((m) => m.user_id === userId && m.is_lead)
}

/** Whether the user may change the crew's members who are not leads. */
export function canChangeMembers(
  has: HasPermission,
  crew: CrewResponse,
  userId: number | null | undefined,
): boolean {
  if (has(Permission.WRITE_CREWS)) return true
  return has(Permission.WRITE_CREW_CAPACITY) && leadsCrew(crew, userId)
}

/** Whether the user may change the person's default shift and absences. */
export function canChangePresence(
  has: HasPermission,
  person: PersonResponse,
  userId: number | null | undefined,
  crews: CrewResponse[],
): boolean {
  if (has(Permission.WRITE_CREWS)) return true
  if (!has(Permission.WRITE_CREW_CAPACITY) || userId == null) return false
  return crews.some((crew) => person.crew_ids.includes(crew.id) && leadsCrew(crew, userId))
}
