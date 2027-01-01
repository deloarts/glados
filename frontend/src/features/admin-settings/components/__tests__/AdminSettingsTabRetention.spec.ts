import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import OpenVue from 'openvue/config'
import ToastService from 'openvue/toastservice'
import type { ConfirmationOptions } from 'openvue/confirmationoptions'

import { i18n } from '@/core/i18n'
import { useCurrentUserStore } from '@/core/stores/currentUserStore'
import { Permission } from '@/core/auth/permissions'
import { userWithPermissions } from '@/test-utils/factories'
import { useAdminSettingsStore } from '../../stores/adminSettingsStore'

import type { AllAdminSettings } from '../../types/adminSettingsTypes'

const requireMock = vi.fn<(options: ConfirmationOptions) => void>()
vi.mock('openvue/useconfirm', () => ({ useConfirm: () => ({ require: requireMock }) }))

const putMock = vi.fn<(url: string, payload: unknown) => Promise<unknown>>()
vi.mock('@/core/api', () => ({
  default: { put: (url: string, payload: unknown) => putMock(url, payload) },
}))

import AdminSettingsTabRetention from '../AdminSettingsTabRetention.vue'

const stored = {
  id: 1,
  public_id: '11111111-1111-1111-1111-111111111111',
  log_retention_days: 90,
  audit_retention_days: 365,
  soft_delete_cleanup_days: 0,
}

async function saveWith(before: number, typed: number | null) {
  const pinia = createPinia()
  setActivePinia(pinia)
  useCurrentUserStore().user = userWithPermissions([Permission.WRITE_SETTINGS])
  useAdminSettingsStore().settings = {
    retention: { ...stored, meeting_retention_days: before },
  } as unknown as AllAdminSettings
  const wrapper = mount(AdminSettingsTabRetention, {
    global: { plugins: [pinia, OpenVue, ToastService, i18n] },
  })
  const fields = wrapper.findAllComponents({ name: 'InputNumber' })
  fields[3]!.vm.$emit('update:modelValue', typed)
  await wrapper
    .findAllComponents({ name: 'Button' })
    .find((b) => b.props('label') === i18n.global.t('common.save'))!
    .trigger('click')
  await flushPromises()
}

describe('AdminSettingsTabRetention', () => {
  beforeEach(() => {
    requireMock.mockReset()
    putMock.mockReset().mockResolvedValue({ data: { ...stored, meeting_retention_days: 3 } })
  })

  it.each([
    [0, 3],
    [1000, 3],
  ])('asks before a period of %i days becomes %i', async (before, typed) => {
    await saveWith(before, typed)

    expect(requireMock).toHaveBeenCalledOnce()
    expect(requireMock.mock.calls[0]![0].message).toContain('3 ')
    expect(putMock).not.toHaveBeenCalled()

    requireMock.mock.calls[0]![0].accept!()
    await flushPromises()
    expect(putMock).toHaveBeenCalledOnce()
    expect(putMock.mock.calls[0]![1]).toMatchObject({ meeting_retention_days: 3 })
  })

  it('saves nothing when the question is declined', async () => {
    await saveWith(0, 3)
    requireMock.mock.calls[0]![0].reject!()
    await flushPromises()
    expect(putMock).not.toHaveBeenCalled()
  })

  it.each([
    [400, 0],
    [400, 400],
    [400, 500],
    [400, null],
  ])('saves at once when %i days become %s', async (before, typed) => {
    await saveWith(before, typed)
    expect(requireMock).not.toHaveBeenCalled()
    expect(putMock).toHaveBeenCalledOnce()
  })
})
