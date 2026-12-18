import { describe, it, expect } from 'vitest'
import { nextTick } from 'vue'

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
    project_number: null,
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

  it('groups the lots under their project in one table and marks only a turning status', () => {
    const wrapper = mountWithApp(AutoPlanPromiseChanges, {
      props: {
        lots: [
          change({ id: 2, number: 'LOT-2', project_number: 'PRJ-5', after_status: 'red', turns: true }),
          change({ id: 1, number: 'LOT-1', project_number: 'PRJ-5' }),
          change({ id: 3, number: 'LOT-3', project_number: 'PRJ-9' }),
        ],
        projects: [change({ id: 5, number: 'PRJ-5', before_status: null, before_finish: null, after_status: 'red' })],
      },
    })
    const turns = t('productionSchedule.autoPlan.review.promises.turns')

    const rows = wrapper.find('[data-testid="autoplan-promise-lots"]').findAll('tbody tr')
    expect(rows.map((row) => row.text().match(/LOT-\d/)?.[0])).toEqual(['LOT-1', 'LOT-2', 'LOT-3'])
    expect(rows[0]!.text()).toContain('PRJ-5')
    expect(rows[0]!.find('[data-testid="autoplan-promise-project"]').text()).toContain(t('production.promise.status.red'))
    // The project cells span both of its lots, so the second row has none.
    expect(rows[1]!.text()).not.toContain('PRJ-5')
    expect(rows[0]!.text()).not.toContain(turns)
    expect(rows[1]!.text()).toContain(turns)
    expect(rows[2]!.text()).toContain('PRJ-9')
    expect(wrapper.find('[data-testid="autoplan-promise-projects"]').exists()).toBe(false)
  })

  it('gives a project whose lots all keep their promise a row of its own', () => {
    const wrapper = mountWithApp(AutoPlanPromiseChanges, {
      props: { lots: [], projects: [change({ id: 5, number: 'PRJ-5', after_status: 'yellow' })] },
    })

    const rows = wrapper.find('[data-testid="autoplan-promise-lots"]').findAll('tbody tr')
    expect(rows).toHaveLength(1)
    expect(rows[0]!.text()).toContain('PRJ-5')
    expect(wrapper.text()).not.toContain(t('productionSchedule.autoPlan.review.promises.none'))
  })

  it('highlights every lot row of a project when one of its rows is hovered', async () => {
    const wrapper = mountWithApp(AutoPlanPromiseChanges, {
      props: {
        lots: [
          change({ id: 1, number: 'LOT-1', project_number: 'PRJ-5' }),
          change({ id: 2, number: 'LOT-2', project_number: 'PRJ-5' }),
          change({ id: 3, number: 'LOT-3', project_number: 'PRJ-9' }),
        ],
        projects: [],
      },
    })
    const rows = () => wrapper.find('[data-testid="autoplan-promise-lots"]').findAll('tbody tr')

    // The first row holds the project's merged cells.
    await rows()[0]!.find('td').trigger('mouseover')
    await nextTick()
    expect(rows().map((row) => row.classes('project-row--hovered'))).toEqual([true, true, false])

    await wrapper.find('[data-testid="autoplan-promise-changes"]').trigger('mouseleave')
    await nextTick()
    expect(rows().some((row) => row.classes('project-row--hovered'))).toBe(false)
  })
})
