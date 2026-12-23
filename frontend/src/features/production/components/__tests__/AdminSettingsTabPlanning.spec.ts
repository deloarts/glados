import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

import { mountWithApp } from '@/test-utils/mountWithApp'
import { i18n } from '@/core/i18n'
import { useCurrentUserStore } from '@/core/stores/currentUserStore'
import { userWithPermissions } from '@/test-utils/factories'
import { useAdminSettingsStore } from '@/features/admin-settings'

import type { AdminPlanningSettings, AllAdminSettings } from '@/features/admin-settings'

const putMock = vi.fn<(url: string, payload: unknown) => Promise<unknown>>()

vi.mock('@/core/api', () => ({
  default: {
    get: vi.fn<() => Promise<unknown>>().mockResolvedValue({ data: {} }),
    put: (url: string, payload: unknown) => putMock(url, payload),
  },
}))

import AdminSettingsTabPlanning from '../AdminSettingsTabPlanning.vue'

function makePlanningSettings(
  overrides: Partial<AdminPlanningSettings> = {},
): AdminPlanningSettings {
  return {
    id: 1,
    public_id: '11111111-1111-1111-1111-111111111111',
    commit_horizon_working_days: 5,
    commit_stale_working_days: 2,
    dispatch_tolerance: 3,
    release_mode: 'automatic',
    plan_retention_days: 400,
    booking_quality_since: '2026-11-27T08:00:00Z',
    buffer_margin_working_days: 2,
    promise_hysteresis_minutes: 120,
    default_material_lead_days: 10,
    digest_mail_enabled: false,
    digest_time: '06:00:00',
    learning_mode: 'show_only',
    learning_anchor_weight: 2,
    learning_half_life_days: 182,
    learning_revision_threshold: 25,
    learning_min_samples: 3,
    engine_time_budget_seconds: 10,
    plan_with_people: true,
    ...overrides,
  }
}

async function mountTab(permissions: string[], planning: AdminPlanningSettings) {
  const pinia = createPinia()
  setActivePinia(pinia)
  useCurrentUserStore().user = userWithPermissions(permissions)
  useAdminSettingsStore().settings = { planning } as unknown as AllAdminSettings

  const wrapper = mountWithApp(AdminSettingsTabPlanning, { pinia, attachTo: document.body })
  await flushPromises()
  return wrapper
}

function input(wrapper: ReturnType<typeof mount>, labelKey: string, control = 'InputNumber') {
  const label = i18n.global.t(labelKey) as string
  const row = wrapper
    .findAll('.field-row')
    .find((r) => r.find('label').exists() && r.find('label').text().startsWith(label))
  return row!.findComponent({ name: control })
}

function saveButton(wrapper: ReturnType<typeof mount>) {
  return wrapper
    .findAllComponents({ name: 'Button' })
    .find((b) => b.props('label') === (i18n.global.t('common.save') as string))!
}

describe('AdminSettingsTabPlanning', () => {
  beforeEach(() => {
    putMock.mockReset()
  })

  it('shows the stored horizon, retention and the start of the booking quality view', async () => {
    const wrapper = await mountTab(
      ['write:settings'],
      makePlanningSettings({ commit_horizon_working_days: 7, plan_retention_days: 365 }),
    )

    expect(input(wrapper, 'adminSettings.planning.commitHorizonWorkingDays').props('modelValue')).toBe(7)
    expect(input(wrapper, 'adminSettings.planning.planRetentionDays').props('modelValue')).toBe(365)
    expect(wrapper.text()).toContain(i18n.global.t('adminSettings.planning.bookingQualitySince'))
    expect(wrapper.text()).toContain('2026')

    wrapper.unmount()
  })

  it('sends every editable setting on save and never the booking quality start', async () => {
    putMock.mockResolvedValue({ data: makePlanningSettings({ commit_horizon_working_days: 10 }) })
    const wrapper = await mountTab(['write:settings'], makePlanningSettings())

    await input(wrapper, 'adminSettings.planning.commitHorizonWorkingDays').vm.$emit(
      'update:modelValue',
      10,
    )
    await saveButton(wrapper).trigger('click')
    await flushPromises()

    expect(putMock).toHaveBeenCalledWith('/admin/settings/planning', {
      commit_horizon_working_days: 10,
      commit_stale_working_days: 2,
      dispatch_tolerance: 3,
      release_mode: 'automatic',
      plan_retention_days: 400,
      buffer_margin_working_days: 2,
      promise_hysteresis_minutes: 120,
      default_material_lead_days: 10,
      digest_mail_enabled: false,
      digest_time: '06:00',
      learning_mode: 'show_only',
      learning_anchor_weight: 2,
      learning_half_life_days: 182,
      learning_revision_threshold: 25,
      learning_min_samples: 3,
      engine_time_budget_seconds: 10,
      plan_with_people: true,
    })

    wrapper.unmount()
  })

  it('shows the learning settings and sends a changed half-life and mode', async () => {
    putMock.mockResolvedValue({ data: makePlanningSettings() })
    const wrapper = await mountTab(
      ['write:settings'],
      makePlanningSettings({ learning_anchor_weight: 4, learning_min_samples: 5 }),
    )

    expect(input(wrapper, 'adminSettings.planning.learningAnchorWeight').props('modelValue')).toBe(4)
    expect(input(wrapper, 'adminSettings.planning.learningMinSamples').props('modelValue')).toBe(5)
    await input(wrapper, 'adminSettings.planning.learningHalfLifeDays').vm.$emit(
      'update:modelValue',
      90,
    )
    await input(wrapper, 'adminSettings.planning.learningMode', 'Select').vm.$emit(
      'update:modelValue',
      'off',
    )
    await saveButton(wrapper).trigger('click')
    await flushPromises()

    expect(putMock).toHaveBeenCalledWith(
      '/admin/settings/planning',
      expect.objectContaining({
        learning_mode: 'off',
        learning_half_life_days: 90,
        learning_anchor_weight: 4,
        learning_min_samples: 5,
      }),
    )

    wrapper.unmount()
  })

  it('sends a changed release mode', async () => {
    putMock.mockResolvedValue({ data: makePlanningSettings({ release_mode: 'manual' }) })
    const wrapper = await mountTab(['write:settings'], makePlanningSettings())

    const release = input(wrapper, 'adminSettings.planning.releaseMode', 'Select')
    expect(release.props('modelValue')).toBe('automatic')
    await release.vm.$emit('update:modelValue', 'manual')
    await saveButton(wrapper).trigger('click')
    await flushPromises()

    expect(putMock).toHaveBeenCalledWith(
      '/admin/settings/planning',
      expect.objectContaining({ release_mode: 'manual' }),
    )

    wrapper.unmount()
  })

  it('sends a changed engine time budget', async () => {
    putMock.mockResolvedValue({ data: makePlanningSettings() })
    const wrapper = await mountTab(['write:settings'], makePlanningSettings())

    await input(wrapper, 'adminSettings.planning.engineTimeBudgetSeconds').vm.$emit(
      'update:modelValue',
      30,
    )
    await saveButton(wrapper).trigger('click')
    await flushPromises()

    expect(putMock).toHaveBeenCalledWith(
      '/admin/settings/planning',
      expect.objectContaining({ engine_time_budget_seconds: 30 }),
    )

    wrapper.unmount()
  })

  it('shows plan with people with its hint and sends it switched off', async () => {
    putMock.mockResolvedValue({ data: makePlanningSettings({ plan_with_people: false }) })
    const wrapper = await mountTab(['write:settings'], makePlanningSettings())
    const label = i18n.global.t('adminSettings.planning.planWithPeople') as string
    const row = wrapper
      .findAll('.field-row')
      .find((r) => r.find('label').exists() && r.find('label').text().startsWith(label))!
    const toggle = row.findComponent({ name: 'ToggleSwitch' })

    expect(row.text()).toContain(i18n.global.t('adminSettings.planning.planWithPeopleHint'))
    expect(toggle.props('modelValue')).toBe(true)
    await toggle.vm.$emit('update:modelValue', false)
    await saveButton(wrapper).trigger('click')
    await flushPromises()

    expect(putMock).toHaveBeenCalledWith(
      '/admin/settings/planning',
      expect.objectContaining({ plan_with_people: false }),
    )

    wrapper.unmount()
  })

  it('shows the promise settings and sends a changed margin', async () => {
    putMock.mockResolvedValue({ data: makePlanningSettings() })
    const wrapper = await mountTab(
      ['write:settings'],
      makePlanningSettings({ buffer_margin_working_days: 3, digest_time: '07:30:00' }),
    )

    expect(input(wrapper, 'adminSettings.planning.bufferMarginWorkingDays').props('modelValue')).toBe(3)
    expect(input(wrapper, 'adminSettings.planning.promiseHysteresisMinutes').props('modelValue')).toBe(120)
    await input(wrapper, 'adminSettings.planning.bufferMarginWorkingDays').vm.$emit('update:modelValue', 4)
    await saveButton(wrapper).trigger('click')
    await flushPromises()

    expect(putMock).toHaveBeenCalledWith(
      '/admin/settings/planning',
      expect.objectContaining({ buffer_margin_working_days: 4, digest_time: '07:30' }),
    )

    wrapper.unmount()
  })

  it('is disabled without write:settings', async () => {
    const wrapper = await mountTab(['read:settings'], makePlanningSettings())

    expect(input(wrapper, 'adminSettings.planning.commitHorizonWorkingDays').props('disabled')).toBe(true)
    expect(saveButton(wrapper).attributes('disabled')).toBeDefined()

    wrapper.unmount()
  })
})
