import { describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

import { Permission } from '@/core/auth/permissions'
import { useCurrentUserStore } from '@/core/stores/currentUserStore'
import { mountWithApp } from '@/test-utils/mountWithApp'
import { userWithPermissions } from '@/test-utils/factories'

import type { CrewResponse, CrewSaveRequest } from '../types/crewTypes'

const updateCrewMock = vi.fn<(id: number, payload: CrewSaveRequest) => Promise<CrewResponse>>()

vi.mock('../api/crews', () => ({
  getCrews: async () => ({ items: [], total: 0, limit: 25, skip: 0 }),
  createCrew: vi.fn<() => Promise<unknown>>(),
  updateCrew: (id: number, payload: CrewSaveRequest) => updateCrewMock(id, payload),
  archiveCrew: vi.fn<() => Promise<unknown>>(),
  restoreCrew: vi.fn<() => Promise<unknown>>(),
  placeCrew: vi.fn<() => Promise<unknown>>(),
}))
vi.mock('../api/people', () => ({
  getUserGroups: async () => [],
}))
vi.mock('@/core/api/users/getUserDirectory', () => ({
  getUserDirectory: async () => ({ items: [], total: 0, limit: 0, skip: 0 }),
}))
vi.mock('@/core/api', () => ({
  default: {
    get: vi.fn<() => Promise<unknown>>().mockResolvedValue({
      data: { items: [], total: 0, limit: 25, skip: 0 },
    }),
  },
}))

import CrewFormDialog from '../components/CrewFormDialog.vue'
import { LEAD_ID, MEMBER_ID, crew } from './fixtures'

async function openAs(permissions: string[], userId: number) {
  const pinia = createPinia()
  setActivePinia(pinia)
  useCurrentUserStore().user = userWithPermissions(permissions, { id: userId })
  const wrapper = mountWithApp(CrewFormDialog, {
    pinia,
    attachTo: document.body,
    props: { visible: false, crew: crew() },
  })
  await flushPromises()
  await wrapper.setProps({ visible: true })
  await flushPromises()
  return wrapper
}

function removeButton(name: string): HTMLButtonElement | null {
  return document.body.querySelector<HTMLButtonElement>(`button[aria-label="Remove ${name}"]`)
}

describe('CrewFormDialog', () => {
  it('lets a lead remove a member who is not a lead and nothing else', async () => {
    const wrapper = await openAs([Permission.WRITE_CREW_CAPACITY], LEAD_ID)

    expect(document.body.querySelector<HTMLInputElement>('#crew-name')?.disabled).toBe(true)
    expect(document.body.querySelector<HTMLInputElement>(`#crew-lead-${LEAD_ID}`)?.disabled).toBe(
      true,
    )
    expect(removeButton('Lea Lead')?.disabled).toBe(true)
    expect(removeButton('Max Member')?.disabled).toBe(false)

    updateCrewMock.mockResolvedValue(crew())
    removeButton('Max Member')?.click()
    await flushPromises()
    document.body.querySelector<HTMLFormElement>('form.crew-form')?.requestSubmit()
    await flushPromises()

    expect(updateCrewMock).toHaveBeenCalledWith(
      1,
      expect.objectContaining({
        name: 'Milling',
        members: [{ user_id: LEAD_ID, is_lead: true }],
      }),
    )
    wrapper.unmount()
  })

  it('lets write:crews change the name and the leads', async () => {
    const wrapper = await openAs([Permission.WRITE_CREWS], 1)

    expect(document.body.querySelector<HTMLInputElement>('#crew-name')?.disabled).toBe(false)
    expect(
      document.body.querySelector<HTMLInputElement>(`#crew-lead-${MEMBER_ID}`)?.disabled,
    ).toBe(false)
    expect(removeButton('Lea Lead')?.disabled).toBe(false)
    wrapper.unmount()
  })

  it('marks a deactivated member and keeps the crew saveable', async () => {
    const wrapper = await openAs([Permission.WRITE_CREWS], 1)
    const [lead, member] = crew().members
    await wrapper.setProps({ visible: false })
    await wrapper.setProps({ crew: crew({ members: [lead!, { ...member!, is_active: false }] }) })
    await wrapper.setProps({ visible: true })
    await flushPromises()

    const rows = [...document.body.querySelectorAll('[data-testid="crew-members"] li')]
    expect(rows.map((row) => row.textContent?.includes('Deactivated'))).toEqual([false, true])
    expect(rows[1]!.textContent).toContain('does not count')

    updateCrewMock.mockClear()
    updateCrewMock.mockResolvedValue(crew())
    document.body.querySelector<HTMLFormElement>('form.crew-form')?.requestSubmit()
    await flushPromises()
    expect(updateCrewMock.mock.calls[0]![1].members).toHaveLength(2)
    wrapper.unmount()
  })
})
