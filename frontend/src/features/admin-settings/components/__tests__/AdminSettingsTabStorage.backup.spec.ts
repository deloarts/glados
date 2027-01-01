import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

import { i18n } from '@/core/i18n'
import { useCurrentUserStore } from '@/core/stores/currentUserStore'
import { makeArkBackup, makeArkRun, makeBackupOverview } from '@/test-utils/backupFactories'
import { userWithPermissions } from '@/test-utils/factories'
import { mountWithApp } from '@/test-utils/mountWithApp'
import { useAdminSettingsStore } from '../../stores/adminSettingsStore'
import type { AllAdminSettings } from '../../types/adminSettingsTypes'

type Call = (url: string, payload?: unknown) => Promise<{ data: unknown }>
const getMock = vi.fn<Call>()
const putMock = vi.fn<Call>()
const postMock = vi.fn<Call>()

vi.mock('@/core/api', () => ({
  default: {
    get: (url: string) => getMock(url),
    put: (url: string, payload: unknown) => putMock(url, payload),
    post: (url: string, payload: unknown) => postMock(url, payload),
  },
}))

import AdminSettingsTabStorage from '../AdminSettingsTabStorage.vue'

const t = (key: string) => i18n.global.t(`adminSettings.backup.${key}`)

const STORAGE = {
  provider: 'local',
  enabled: true,
  connection: { local_dir: '/app/media', endpoint_url: null },
  disk_warning_percent: 90,
}

async function mountTab(overview: unknown, permissions = ['write:settings']) {
  getMock.mockResolvedValue({ data: overview })
  const pinia = createPinia()
  setActivePinia(pinia)
  useCurrentUserStore().user = userWithPermissions(permissions)
  useAdminSettingsStore().settings = { storage: STORAGE } as unknown as AllAdminSettings
  const wrapper = mountWithApp(AdminSettingsTabStorage, { pinia, attachTo: document.body })
  await flushPromises()
  return wrapper
}

type Wrapper = Awaited<ReturnType<typeof mountTab>>

function button(wrapper: Wrapper, label: string) {
  return wrapper.findAllComponents({ name: 'Button' }).find((b) => b.props('label') === label)
}

function isDisabled(wrapper: Wrapper, label: string) {
  return (button(wrapper, label)!.element as HTMLButtonElement).disabled
}

describe('AdminSettingsTabStorage backup section', () => {
  beforeEach(() => {
    for (const mock of [getMock, putMock, postMock]) mock.mockReset()
  })

  it('warns while there is no copy anywhere else', async () => {
    const overview = makeBackupOverview()
    for (const enabled of [false, true]) {
      overview.status!.cloud = { ...overview.status!.cloud, enabled }
      const wrapper = await mountTab(overview)
      expect(wrapper.find('[data-testid="backup-no-second-copy"]').exists()).toBe(!enabled)
      wrapper.unmount()
    }
  })

  it('says that backups are off on a server without Ark and offers no run', async () => {
    const wrapper = await mountTab({
      enabled: false,
      status: null,
      config: null,
      sources: null,
      runs: [],
      backups: [],
    })

    expect(wrapper.find('[data-testid="backup-disabled"]').text()).toBe(t('disabled'))
    expect(button(wrapper, t('start.manual'))).toBeUndefined()

    wrapper.unmount()
  })

  it('shows an error with a way to try again when the state cannot be read', async () => {
    getMock.mockRejectedValueOnce(new Error('unreachable'))
    const wrapper = await mountTab(makeBackupOverview())
    expect(wrapper.text()).toContain(t('loadFailed'))

    await button(wrapper, i18n.global.t('common.reload'))!.trigger('click')
    await flushPromises()

    expect(wrapper.text()).not.toContain(t('loadFailed'))
    expect(wrapper.find('[data-testid="backup-state"]').text()).toBe(t('healthy'))

    wrapper.unmount()
  })

  it("shows Ark's problems and whether the backups are encrypted", async () => {
    const problems = [{ code: 'backup_overdue', severity: 'error', message: 'No backup for 3 days' }]
    const wrapper = await mountTab(
      makeBackupOverview({
        healthy: false,
        problems,
        encryption: { enabled: true, recipient: 'age1abc' },
      }),
    )

    expect(wrapper.find('[data-problem="backup_overdue"]').text()).toContain('No backup for 3 days')
    expect(wrapper.find('[data-testid="backup-state"]').text()).toBe(t('unhealthy'))
    expect(wrapper.find('[data-testid="backup-encryption"]').text()).toBe(t('encrypted'))
    expect(wrapper.text()).toContain('age1abc')

    wrapper.unmount()
  })

  it('starts a run and blocks a second one while it works', async () => {
    postMock.mockResolvedValue({ data: makeArkRun({ state: 'queued' }) })
    const wrapper = await mountTab(makeBackupOverview())

    await button(wrapper, t('start.manual'))!.trigger('click')
    await flushPromises()

    expect(postMock).toHaveBeenCalledWith('/admin/settings/backups/runs', { trigger: 'manual' })
    expect(wrapper.find('[data-testid="backup-run"]').exists()).toBe(true)
    expect(isDisabled(wrapper, t('start.verify'))).toBe(true)

    wrapper.unmount()
  })

  it('disables the runs without write:settings', async () => {
    const wrapper = await mountTab(makeBackupOverview(), [])

    for (const trigger of ['manual', 'restore-test', 'verify']) {
      expect(isDisabled(wrapper, t(`start.${trigger}`))).toBe(true)
    }

    wrapper.unmount()
  })

  it('stores an edited schedule with the Save button of the tab', async () => {
    putMock.mockImplementation((url, payload) =>
      Promise.resolve({ data: url.endsWith('/config') ? payload : STORAGE }),
    )
    const wrapper = await mountTab(makeBackupOverview())
    const keepDays = wrapper
      .findAll('.field-row')
      .find((row) => row.text().includes(t('keepDays')))!
      .findComponent({ name: 'InputNumber' })

    await keepDays.vm.$emit('update:modelValue', 30)
    await button(wrapper, i18n.global.t('common.save'))!.trigger('click')
    await flushPromises()

    expect(putMock).toHaveBeenCalledWith(
      '/admin/settings/backups/config',
      expect.objectContaining({ keep_days: 30, hour_utc: 3 }),
    )

    wrapper.unmount()
  })

  it('offers to confirm a shrunk source until it is confirmed', async () => {
    const last_run = makeArkRun({
      state: 'failed',
      issues: [{ code: 'source_shrunk', message: 'x', source: 'local' }],
    })
    const wrapper = await mountTab(makeBackupOverview({ last_run }))
    postMock.mockResolvedValue({ data: undefined })
    const confirmed = {
      generation: 1,
      received: null,
      confirmed: null,
      accept_shrink: ['local'],
      sources: [],
    }
    getMock.mockResolvedValue({ data: makeBackupOverview({ last_run }, { sources: confirmed }) })

    await button(wrapper, t('confirmShrink'))!.trigger('click')
    await flushPromises()

    expect(postMock.mock.calls[0]?.[0]).toBe('/admin/settings/backups/sources/local/accept-shrink')
    expect(wrapper.find('[data-shrunk="local"]').exists()).toBe(false)

    wrapper.unmount()
  })

  it('explains the restore of a backup with its variables filled in', async () => {
    const backup = makeArkBackup({ encrypted: true })
    const wrapper = await mountTab(makeBackupOverview({}, { backups: [backup] }))

    await button(wrapper, t('list.howToRestore'))!.trigger('click')
    await flushPromises()

    const dialog = document.body.querySelector('[role="dialog"]')!
    expect(dialog.textContent).toContain(`ARK_RESTORE_BACKUP=${backup.id}`)
    expect(dialog.textContent).toContain(`ARK_RESTORE_CONFIRM=${backup.id}`)
    expect(dialog.textContent).toContain('COMPOSE_PROFILES=ark-restore')
    expect(dialog.textContent).toContain(t('restore.encryptedHint'))

    wrapper.unmount()
  })
})
