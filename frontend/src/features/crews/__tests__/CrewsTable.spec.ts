import { describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

import { Permission } from '@/core/auth/permissions'
import { useCurrentUserStore } from '@/core/stores/currentUserStore'
import { mountWithApp } from '@/test-utils/mountWithApp'
import { userWithPermissions } from '@/test-utils/factories'

vi.mock('../api/crews', async () => {
  const { crew } = await import('./fixtures')
  return {
    getCrews: async () => ({ items: [crew()], total: 1, limit: 25, skip: 0 }),
    createCrew: vi.fn<() => Promise<unknown>>(),
    updateCrew: vi.fn<() => Promise<unknown>>(),
    archiveCrew: vi.fn<() => Promise<unknown>>(),
    restoreCrew: vi.fn<() => Promise<unknown>>(),
    placeCrew: vi.fn<() => Promise<unknown>>(),
  }
})
vi.mock('@/core/api', () => ({
  default: {
    get: vi.fn<() => Promise<unknown>>().mockResolvedValue({
      data: { items: [], total: 0, limit: 25, skip: 0 },
    }),
  },
}))

import CrewsTable from '../components/CrewsTable.vue'
import { useCrewsStore } from '../stores/crewsStore'
import { LEAD_ID, MEMBER_ID } from './fixtures'

async function mountAs(userId: number, permissions: string[]) {
  const pinia = createPinia()
  setActivePinia(pinia)
  useCurrentUserStore().user = userWithPermissions(permissions, { id: userId })
  useCrewsStore().showActions = true
  const wrapper = mountWithApp(CrewsTable, { pinia })
  await flushPromises()
  return wrapper
}

function editButton(wrapper: Awaited<ReturnType<typeof mountAs>>) {
  return wrapper.find('button[aria-label="Edit Crew"]')
}

describe('CrewsTable', () => {
  it('lists the crew with its members and opens editing to its lead', async () => {
    const wrapper = await mountAs(LEAD_ID, [Permission.WRITE_CREW_CAPACITY])

    expect(wrapper.text()).toContain('Milling')
    expect(wrapper.text()).toContain('Lea Lead')
    expect(wrapper.text()).toContain('Max Member')
    expect(editButton(wrapper).attributes('disabled')).toBeUndefined()
    expect(wrapper.find('button[aria-label="Archive"]').attributes('disabled')).toBeDefined()
    wrapper.unmount()
  })

  it('keeps editing closed to a member who does not lead', async () => {
    const wrapper = await mountAs(MEMBER_ID, [Permission.WRITE_CREW_CAPACITY])

    expect(editButton(wrapper).attributes('disabled')).toBeDefined()
    wrapper.unmount()
  })
})
