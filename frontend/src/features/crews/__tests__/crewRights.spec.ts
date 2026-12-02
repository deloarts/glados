import { describe, expect, it } from 'vitest'

import { Permission } from '@/core/auth/permissions'

import { canChangeMembers, canChangePresence, leadsCrew } from '../utils/crewRights'
import { LEAD_ID, MEMBER_ID, crew, person } from './fixtures'

function holding(...permissions: string[]): (permission: string) => boolean {
  return (permission) => permissions.includes(permission)
}

describe('crewRights', () => {
  it('lets write:crews change every crew and everybody', () => {
    const has = holding(Permission.WRITE_CREWS)
    expect(canChangeMembers(has, crew(), 99)).toBe(true)
    expect(canChangePresence(has, person(), 99, [crew()])).toBe(true)
  })

  it('lets a lead with write:crew_capacity change only their own crews', () => {
    const has = holding(Permission.WRITE_CREW_CAPACITY)
    expect(leadsCrew(crew(), LEAD_ID)).toBe(true)
    expect(canChangeMembers(has, crew(), LEAD_ID)).toBe(true)
    expect(canChangeMembers(has, crew(), MEMBER_ID)).toBe(false)
    expect(canChangePresence(has, person(), LEAD_ID, [crew()])).toBe(true)
    expect(canChangePresence(has, person({ crew_ids: [2] }), LEAD_ID, [crew()])).toBe(false)
  })

  it('gives a lead without the permission nothing', () => {
    expect(canChangeMembers(holding(), crew(), LEAD_ID)).toBe(false)
  })
})
