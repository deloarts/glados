import type { CrewResponse, PersonResponse, ShiftResponse } from '../types/crewTypes'

export const LEAD_ID = 5
export const MEMBER_ID = 7

export function crew(overrides: Partial<CrewResponse> = {}): CrewResponse {
  return {
    id: 1,
    public_id: '11111111-1111-1111-1111-111111111111',
    created: '2026-03-02T08:00:00Z',
    changed: null,
    archived: false,
    name: 'Milling',
    note: null,
    members: [
      { user_id: LEAD_ID, full_name: 'Lea Lead', is_lead: true, is_active: true },
      { user_id: MEMBER_ID, full_name: 'Max Member', is_lead: false, is_active: true },
    ],
    fabrication_method_ids: [],
    inspection_method_ids: [],
    creator_id: 1,
    creator_full_name: 'Planner',
    changed_by_id: null,
    changed_by_full_name: null,
    changes: [],
    ...overrides,
  }
}

export function shift(overrides: Partial<ShiftResponse> = {}): ShiftResponse {
  return {
    id: 3,
    public_id: '33333333-3333-3333-3333-333333333333',
    created: '2026-03-02T08:00:00Z',
    changed: null,
    archived: false,
    name: 'Early',
    note: null,
    weekly_hours: Object.fromEntries(
      [0, 1, 2, 3, 4, 5, 6].map((d) => [d, d < 5 ? [{ start: '06:00', minutes: 480 }] : []]),
    ),
    weekly_minutes: 2400,
    creator_id: 1,
    creator_full_name: 'Planner',
    changed_by_id: null,
    changed_by_full_name: null,
    changes: [],
    ...overrides,
  }
}

export function person(overrides: Partial<PersonResponse> = {}): PersonResponse {
  return {
    user_id: MEMBER_ID,
    full_name: 'Max Member',
    crew_ids: [1],
    lead_of_crew_ids: [],
    default_shift_id: 3,
    max_daily_minutes: null,
    plannable_share: 85,
    ...overrides,
  }
}
