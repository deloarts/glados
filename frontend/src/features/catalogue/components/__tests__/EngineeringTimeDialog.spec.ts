import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ConfirmationService from 'openvue/confirmationservice'
import InputNumber from 'openvue/inputnumber'

import { Permission } from '@/core/auth/permissions'
import { useCurrentUserStore } from '@/core/stores/currentUserStore'
import { userWithPermissions } from '@/test-utils/factories'
import { mountWithApp } from '@/test-utils/mountWithApp'
import type { EngineeringTimeResponse } from '../../types/engineeringTime'

vi.mock('@/core/api/users/getUserDirectory', () => ({
  getUserDirectory: async () => ({ items: [], total: 0, limit: 0, skip: 0 }),
}))

const api = vi.hoisted(() => ({
  getEngineeringTimes: vi.fn(),
  createEngineeringTime: vi.fn(),
  updateEngineeringTime: vi.fn(),
  deleteEngineeringTime: vi.fn(),
}))
vi.mock('../../api/engineeringTimes', () => api)

import EngineeringTimeDialog from '../EngineeringTimeDialog.vue'

const ENTRY: EngineeringTimeResponse = {
  id: 5,
  public_id: 'entry-5',
  created: '2026-05-04T08:00:00Z',
  changed: null,
  made_item_id: 1,
  person_id: 42,
  person_full_name: 'Ada',
  worked_on: '2026-05-04',
  minutes: 90,
  source: 'manual',
  note: null,
  hourly: 8000,
  amount: 12000,
  costs_hidden: false,
  creator_id: 42,
  creator_full_name: 'Ada',
  changed_by_id: null,
  changed_by_full_name: null,
  changes: [],
}

async function mountDialog(permissions: string[]) {
  const pinia = createPinia()
  setActivePinia(pinia)
  useCurrentUserStore().user = userWithPermissions(permissions)
  const wrapper = mountWithApp(EngineeringTimeDialog, {
    pinia,
    attachTo: document.body,
    global: { plugins: [ConfirmationService] },
    props: { itemId: 1, itemLabel: 'M-1', visible: false },
  })
  await wrapper.setProps({ visible: true })
  await flushPromises()
  return wrapper
}

const save = () =>
  document.body.querySelector<HTMLButtonElement>('[data-testid="engineering-save"]')!

beforeEach(() => {
  api.getEngineeringTimes.mockResolvedValue([ENTRY])
  api.createEngineeringTime.mockResolvedValue(ENTRY)
  api.updateEngineeringTime.mockResolvedValue(ENTRY)
})

afterEach(() => {
  document.body.innerHTML = ''
  vi.clearAllMocks()
})

describe('EngineeringTimeDialog', () => {
  it('lists the entries, with their cost for a reader of costs', async () => {
    await mountDialog([Permission.READ_COSTS])
    expect(document.body.textContent).toContain('1:30 h')
    expect(document.body.textContent).toContain('120.00')
    expect(save().disabled).toBe(true)
  })

  it('leaves the cost column out without read:costs', async () => {
    api.getEngineeringTimes.mockResolvedValue([
      { ...ENTRY, hourly: null, amount: null, costs_hidden: true },
    ])
    await mountDialog([Permission.WRITE_MADE_ITEMS])
    const headers = [...document.body.querySelectorAll('th')].map((th) => th.textContent?.trim())
    expect(headers).toContain('Hours')
    expect(headers).not.toContain('Cost')
    expect(save().disabled).toBe(false)
  })

  it('saves the hours as minutes for the signed-in user and reports the change', async () => {
    const wrapper = await mountDialog([Permission.WRITE_MADE_ITEMS])
    wrapper.findComponent(InputNumber).vm.$emit('update:modelValue', 1.25)
    await flushPromises()
    save().click()
    await flushPromises()
    expect(api.createEngineeringTime).toHaveBeenCalledWith(
      expect.objectContaining({
        made_item_id: 1,
        minutes: 75,
        person_id: useCurrentUserStore().user!.id,
      }),
    )
    expect(wrapper.emitted('changed')).toHaveLength(1)
  })

  it('asks for the hours before it saves', async () => {
    await mountDialog([Permission.WRITE_MADE_ITEMS])
    save().click()
    await flushPromises()
    expect(api.createEngineeringTime).not.toHaveBeenCalled()
    expect(document.body.querySelector('[data-testid="engineering-error"]')).not.toBeNull()
  })
})
