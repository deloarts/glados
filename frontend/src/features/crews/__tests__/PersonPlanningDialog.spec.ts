import { describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

import { Permission } from '@/core/auth/permissions'
import { useCurrentUserStore } from '@/core/stores/currentUserStore'
import { mountWithApp } from '@/test-utils/mountWithApp'
import { userWithPermissions } from '@/test-utils/factories'

import type { PersonPlanningRequest, PersonResponse } from '../types/crewTypes'

const updatePersonMock =
  vi.fn<(userId: number, payload: PersonPlanningRequest) => Promise<PersonResponse>>()

vi.mock('../api/people', () => ({
  updatePerson: (userId: number, payload: PersonPlanningRequest) =>
    updatePersonMock(userId, payload),
}))

import PersonPlanningDialog from '../components/PersonPlanningDialog.vue'
import { LEAD_ID, MEMBER_ID, crew, person, shift } from './fixtures'

async function openAs(permissions: string[], userId: number) {
  const pinia = createPinia()
  setActivePinia(pinia)
  useCurrentUserStore().user = userWithPermissions(permissions, { id: userId })
  const wrapper = mountWithApp(PersonPlanningDialog, {
    pinia,
    attachTo: document.body,
    props: { visible: true, person: person(), shifts: [shift()], crews: [crew()] },
  })
  await flushPromises()
  return wrapper
}

describe('PersonPlanningDialog', () => {
  it('lets a lead change the shift but not the planning figures', async () => {
    const wrapper = await openAs([Permission.WRITE_CREW_CAPACITY], LEAD_ID)

    expect(document.body.querySelector<HTMLInputElement>('#person-share')?.disabled).toBe(true)
    expect(document.body.querySelector<HTMLInputElement>('#person-max')?.disabled).toBe(true)

    updatePersonMock.mockResolvedValue(person())
    document.body.querySelector<HTMLFormElement>('form.planning-form')?.requestSubmit()
    await flushPromises()

    expect(updatePersonMock).toHaveBeenCalledWith(MEMBER_ID, {
      default_shift_id: 3,
      max_daily_minutes: null,
      plannable_share: 85,
    })
    wrapper.unmount()
  })

  it('gives write:crews the planning figures', async () => {
    const wrapper = await openAs([Permission.WRITE_CREWS], 1)

    expect(document.body.querySelector<HTMLInputElement>('#person-share')?.disabled).toBe(false)
    wrapper.unmount()
  })
})
