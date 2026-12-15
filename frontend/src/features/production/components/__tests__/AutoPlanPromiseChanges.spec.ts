import { describe, it, expect } from 'vitest'

import { i18n } from '@/core/i18n'
import { mountWithApp } from '@/test-utils/mountWithApp'
import AutoPlanPromiseChanges from '../AutoPlanPromiseChanges.vue'

import type { PromiseChangeResponse } from '../../types/scheduleBoardResponse'

const t = (key: string) => i18n.global.t(key)

function change(overrides: Partial<PromiseChangeResponse> = {}): PromiseChangeResponse {
  return {
    id: 1,
    number: 'LOT-1',
    target_date: '2026-12-20',
    before_status: 'green',
    before_finish: '2026-12-18T10:00:00Z',
    after_status: 'green',
    after_finish: '2026-12-19T10:00:00Z',
    turns: false,
    ...overrides,
  }
}

describe('AutoPlanPromiseChanges', () => {
  it('says so when the draft changes no promise', () => {
    const wrapper = mountWithApp(AutoPlanPromiseChanges, { props: { lots: [], projects: [] } })

    expect(wrapper.text()).toContain(t('productionSchedule.autoPlan.review.promises.none'))
    expect(wrapper.find('[data-testid="autoplan-promise-lots"]').exists()).toBe(false)
    expect(wrapper.find('[data-testid="autoplan-promise-projects"]').exists()).toBe(false)
  })

  it('lists lots and projects in their own tables and marks only a turning status', () => {
    const wrapper = mountWithApp(AutoPlanPromiseChanges, {
      props: {
        lots: [change({ id: 1, number: 'LOT-1' }), change({ id: 2, number: 'LOT-2', after_status: 'red', turns: true })],
        projects: [change({ id: 5, number: 'PRJ-5', before_status: null, before_finish: null })],
      },
    })
    const turns = t('productionSchedule.autoPlan.review.promises.turns')

    const lots = wrapper.find('[data-testid="autoplan-promise-lots"]')
    const rows = lots.findAll('tbody tr')
    expect(rows).toHaveLength(2)
    expect(rows[0]!.text()).toContain('LOT-1')
    expect(rows[0]!.text()).not.toContain(turns)
    expect(rows[1]!.text()).toContain('LOT-2')
    expect(rows[1]!.text()).toContain(turns)
    expect(rows[1]!.text()).toContain(t('production.promise.status.red'))

    const projects = wrapper.find('[data-testid="autoplan-promise-projects"]')
    expect(projects.text()).toContain('PRJ-5')
    expect(wrapper.text()).not.toContain(t('productionSchedule.autoPlan.review.promises.none'))
  })
})
