import { describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

import { useCurrentUserStore } from '@/core/stores/currentUserStore'
import { userWithPermissions } from '@/test-utils/factories'
import { mountWithApp } from '@/test-utils/mountWithApp'
import { useAdminSettingsStore } from '../../stores/adminSettingsStore'
import type { AllAdminSettings } from '../../types/adminSettingsTypes'

vi.mock('@/core/api', () => ({
  default: { get: vi.fn<() => Promise<unknown>>().mockResolvedValue({ data: {} }) },
}))

import AdminSettingsTabBranding from '../AdminSettingsTabBranding.vue'

describe('AdminSettingsTabBranding', () => {
  it('keeps a typed app name when a logo is uploaded', async () => {
    const pinia = createPinia()
    setActivePinia(pinia)
    useCurrentUserStore().user = userWithPermissions(['write:settings'])
    const store = useAdminSettingsStore()
    const branding = { app_name: 'Glados', app_description: null, footer_text: null, has_logo: false }
    store.settings = { branding } as unknown as AllAdminSettings
    const wrapper = mountWithApp(AdminSettingsTabBranding, { pinia })
    await flushPromises()
    const field = wrapper.findAllComponents({ name: 'InputText' })[0]!
    expect(field.props('modelValue')).toBe('Glados')

    await field.setValue('Typed name')
    // An upload hands the store a fresh copy of the branding settings.
    store.settings = { branding: { ...branding, has_logo: true } } as unknown as AllAdminSettings
    await flushPromises()

    expect((field.element as HTMLInputElement).value).toBe('Typed name')
    wrapper.unmount()
  })
})
