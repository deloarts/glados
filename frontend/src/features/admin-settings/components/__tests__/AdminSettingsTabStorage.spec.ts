import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

import { mountWithApp } from '@/test-utils/mountWithApp'
import { i18n } from '@/core/i18n'
import { useCurrentUserStore } from '@/core/stores/currentUserStore'
import { userWithPermissions } from '@/test-utils/factories'
import { useAdminSettingsStore } from '../../stores/adminSettingsStore'

import type { AdminStorageSettings, AllAdminSettings } from '../../types/adminSettingsTypes'

type StorageConnection = AdminStorageSettings['connection']

// Mirrors AdminSettingsTabGeneral.locales.spec.ts / AdminSettingsTabMaintenance.spec.ts's
// mount/userWithPermissions/store-seeding pattern. Covers the disk_warning_percent field,
// the read-only provider and connection, and the connection test.

const putMock = vi.fn<(url: string, payload: unknown) => Promise<unknown>>()

vi.mock('@/core/api', () => ({
  default: {
    get: vi
      .fn<() => Promise<unknown>>()
      .mockResolvedValue({ data: { items: [], total: 0, limit: 1000, skip: 0 } }),
    put: (url: string, payload: unknown) => putMock(url, payload),
  },
}))

const testStorageMock = vi.fn<() => Promise<void>>()
vi.mock('../../api/testStorage', () => ({
  testStorage: () => testStorageMock(),
}))

import AdminSettingsTabStorage from '../AdminSettingsTabStorage.vue'

function makeConnection(overrides: Partial<StorageConnection> = {}): StorageConnection {
  return {
    local_dir: '/app/media',
    endpoint_url: null,
    bucket: 'objects',
    region: 'us-east-1',
    access_key: null,
    secret_configured: false,
    ...overrides,
  }
}

const S3_CONNECTION = makeConnection({
  endpoint_url: 'http://seaweedfs:8333',
  access_key: 'glados',
  secret_configured: true,
})

function makeStorageSettings(overrides: Partial<AdminStorageSettings> = {}): AdminStorageSettings {
  return {
    id: 1,
    public_id: '11111111-1111-1111-1111-111111111111',
    provider: 'local',
    enabled: true,
    connection: makeConnection(),
    backup_enabled: false,
    backup_path: null,
    backup_cron: null,
    backup_retention_count: 7,
    disk_warning_percent: 90,
    ...overrides,
  }
}

async function mountTab(permissions: string[], storage: AdminStorageSettings) {
  const pinia = createPinia()
  setActivePinia(pinia)
  useCurrentUserStore().user = userWithPermissions(permissions)
  // Seeded directly rather than driven through fetch(): only `storage` is
  // under test, so the rest of AllAdminSettings would be dead weight.
  useAdminSettingsStore().settings = { storage } as unknown as AllAdminSettings

  const wrapper = mountWithApp(AdminSettingsTabStorage, {
    pinia,
    attachTo: document.body,
  })
  await flushPromises()
  return wrapper
}

function fieldRowByLabel(wrapper: ReturnType<typeof mount>, label: string) {
  return wrapper.findAll('.field-row').find((r) => r.text().includes(label))!
}

function diskWarningInput(wrapper: ReturnType<typeof mount>) {
  const label = i18n.global.t('adminSettings.storage.diskWarningPercent') as string
  return fieldRowByLabel(wrapper, label).findComponent({ name: 'InputNumber' })
}

function saveButton(wrapper: ReturnType<typeof mount>) {
  return wrapper
    .findAllComponents({ name: 'Button' })
    .find((b) => b.props('label') === (i18n.global.t('common.save') as string))!
}

describe('AdminSettingsTabStorage disk_warning_percent', () => {
  beforeEach(() => {
    putMock.mockReset()
  })

  it('reflects settings.storage.disk_warning_percent in the field', async () => {
    const wrapper = await mountTab(['write:settings'], makeStorageSettings({ disk_warning_percent: 75 }))

    expect(diskWarningInput(wrapper).props('modelValue')).toBe(75)

    wrapper.unmount()
  })

  it('shows the hint explaining 0 disables and warnings go to the Mail tab', async () => {
    const wrapper = await mountTab(['write:settings'], makeStorageSettings())

    expect(wrapper.text()).toContain(
      i18n.global.t('adminSettings.storage.diskWarningPercentHint'),
    )

    wrapper.unmount()
  })

  it('disables the field without write:settings', async () => {
    const wrapper = await mountTab([], makeStorageSettings())

    expect(diskWarningInput(wrapper).props('disabled')).toBe(true)

    wrapper.unmount()
  })

  it('PUTs disk_warning_percent with the rest of the form on Save', async () => {
    putMock.mockResolvedValue({ data: makeStorageSettings({ disk_warning_percent: 50 }) })
    const wrapper = await mountTab(['write:settings'], makeStorageSettings())

    await diskWarningInput(wrapper).vm.$emit('update:modelValue', 50)
    await saveButton(wrapper).trigger('click')
    await flushPromises()

    expect(putMock).toHaveBeenCalledWith(
      '/admin/settings/storage',
      expect.objectContaining({ disk_warning_percent: 50 }),
    )

    wrapper.unmount()
  })
})

describe('AdminSettingsTabStorage read-only provider and connection', () => {
  function connectionText(wrapper: ReturnType<typeof mount>) {
    return wrapper.find('[data-testid="storage-connection"]').text()
  }

  beforeEach(() => {
    putMock.mockReset()
  })

  it('shows the provider as text, without a choice', async () => {
    const wrapper = await mountTab(['write:settings'], makeStorageSettings({ provider: 's3' }))

    expect(wrapper.find('[data-testid="storage-provider"]').text()).toContain(
      i18n.global.t('adminSettings.storage.providers.s3'),
    )
    expect(wrapper.findAllComponents({ name: 'Select' })).toHaveLength(0)

    wrapper.unmount()
  })

  it('shows only the local directory for a local provider without an endpoint', async () => {
    const wrapper = await mountTab(['write:settings'], makeStorageSettings())

    expect(connectionText(wrapper)).toContain('/app/media')
    expect(connectionText(wrapper)).not.toContain(i18n.global.t('adminSettings.storage.endpoint'))
    expect(wrapper.find('[data-testid="storage-secret-state"]').exists()).toBe(false)

    wrapper.unmount()
  })

  it('shows the S3 connection and whether a secret is set', async () => {
    const wrapper = await mountTab(
      ['write:settings'],
      makeStorageSettings({ provider: 's3', connection: S3_CONNECTION }),
    )

    const text = connectionText(wrapper)
    expect(text).toContain('http://seaweedfs:8333')
    expect(text).toContain('objects')
    expect(text).toContain('us-east-1')
    expect(text).toContain('glados')
    expect(wrapper.find('[data-testid="storage-secret-state"]').text()).toBe(
      i18n.global.t('adminSettings.storage.secretConfigured'),
    )

    wrapper.unmount()
  })

  it('says when the S3 secret is missing', async () => {
    const wrapper = await mountTab(
      ['write:settings'],
      makeStorageSettings({
        provider: 's3',
        connection: makeConnection({ endpoint_url: 'http://seaweedfs:8333' }),
      }),
    )

    expect(wrapper.find('[data-testid="storage-secret-state"]').text()).toBe(
      i18n.global.t('adminSettings.storage.secretMissing'),
    )
    expect(connectionText(wrapper)).toContain(i18n.global.t('adminSettings.storage.notSet'))

    wrapper.unmount()
  })

  it('saves the current provider and no connection fields', async () => {
    putMock.mockResolvedValue({ data: makeStorageSettings({ provider: 's3' }) })
    const wrapper = await mountTab(
      ['write:settings'],
      makeStorageSettings({ provider: 's3', connection: S3_CONNECTION }),
    )

    await saveButton(wrapper).trigger('click')
    await flushPromises()

    const payload = putMock.mock.calls[0]?.[1] as Record<string, unknown>
    expect(payload).toMatchObject({ provider: 's3', enabled: true })
    expect(payload).not.toHaveProperty('endpoint_url')
    expect(payload).not.toHaveProperty('secret_key')

    wrapper.unmount()
  })
})

describe('AdminSettingsTabStorage connection test', () => {
  beforeEach(() => {
    testStorageMock.mockReset()
  })

  function testButton(wrapper: ReturnType<typeof mount>) {
    const label = i18n.global.t('adminSettings.storage.testConnection') as string
    return wrapper.findAllComponents({ name: 'Button' }).find((b) => b.props('label') === label)!
  }

  it('tests the active provider without sending a form', async () => {
    testStorageMock.mockResolvedValue(undefined)
    const wrapper = await mountTab(['write:settings'], makeStorageSettings())

    await testButton(wrapper).trigger('click')
    await flushPromises()

    expect(testStorageMock).toHaveBeenCalledOnce()

    wrapper.unmount()
  })

  it('disables the test without write:settings', async () => {
    const wrapper = await mountTab([], makeStorageSettings())

    expect((testButton(wrapper).element as HTMLButtonElement).disabled).toBe(true)

    wrapper.unmount()
  })
})
