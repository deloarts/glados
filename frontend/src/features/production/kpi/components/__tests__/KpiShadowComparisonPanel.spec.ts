import { describe, it, expect } from 'vitest'

import { mountWithApp } from '@/test-utils/mountWithApp'

import KpiShadowComparisonPanel from '../KpiShadowComparisonPanel.vue'
import type { ShadowComparisonResponse, ShadowRunResponse } from '../../types/shadowComparison'

const score = {
  late_orders: 2,
  late_lot_days: 3,
  undated_orders: 1,
  overlaps: 0,
  violations: 0,
  people_overload_minutes: null,
  people_overloaded_orders: null,
  people_waiting_orders: null,
  no_crew_hours_orders: null,
}

function makeRun(overrides: Partial<ShadowRunResponse> = {}): ShadowRunResponse {
  return {
    created: '2026-12-03T05:00:00Z',
    trigger: 'nightly',
    engine_version: '1',
    orders: 40,
    run_time_ms: 120,
    walk: score,
    engine: score,
    comparison: {
      orders: 40,
      moved: 0,
      dated_only_in_reference: 0,
      dated_only_in_candidate: 0,
      started_earlier: 0,
      started_later: 0,
      largest_shift_minutes: 0,
      mean_shift_minutes: 0,
      lots_finishing_earlier: 0,
      lots_finishing_later: 0,
    },
    engine_with_people: null,
    comparison_with_people: null,
    violations: [],
    failure: null,
    failure_with_people: null,
    ...overrides,
  }
}

function mountPanel(comparison: ShadowComparisonResponse | null) {
  return mountWithApp(KpiShadowComparisonPanel, { props: { comparison } })
}

describe('KpiShadowComparisonPanel', () => {
  it('stays hidden while the comparison is off and no run is on record', () => {
    expect(mountPanel({ mode: 'current', latest: null }).text()).toBe('')
    expect(mountPanel(null).text()).toBe('')
  })

  it('says so before the first run and marks the comparison as experimental', () => {
    const text = mountPanel({ mode: 'shadow', latest: null }).text()

    expect(text).toContain('Shadow Comparison')
    expect(text).toContain('Experimental')
    expect(text).toContain('No shadow run recorded yet.')
  })

  it('shows that both scheduled the same, with both scores', () => {
    const wrapper = mountPanel({ mode: 'shadow', latest: makeRun() })

    expect(wrapper.find('[data-testid="shadow-moved"]').text()).toBe(
      'Both scheduled all 40 orders the same.',
    )
    expect(wrapper.find('[data-testid="shadow-shifts"]').exists()).toBe(false)
    expect(wrapper.text()).toContain('Orders past target date')
    expect(wrapper.text()).toContain('nightly: 40 orders in 120 ms')
  })

  it('counts the orders scheduled differently and how far they moved', () => {
    const run = makeRun({ trigger: 'auto_plan' })
    run.comparison = {
      ...run.comparison!,
      moved: 3,
      started_earlier: 1,
      started_later: 2,
      largest_shift_minutes: 150,
      lots_finishing_later: 1,
    }
    const wrapper = mountPanel({ mode: 'shadow', latest: run })

    expect(wrapper.find('[data-testid="shadow-moved"]').text()).toBe(
      '3 of 40 orders scheduled differently.',
    )
    expect(wrapper.find('[data-testid="shadow-shifts"]').text()).toBe(
      '1 start earlier and 2 later, by up to 2.5 h; 0 lots finish earlier and 1 later.',
    )
    expect(wrapper.text()).toContain('after Auto-Plan')
  })

  it('adds the run with people as a third column, with the people rows once a crew exists', () => {
    const people = {
      people_overload_minutes: 90,
      people_overloaded_orders: 2,
      people_waiting_orders: 0,
      no_crew_hours_orders: 0,
    }
    const run = makeRun({
      engine_version: '3',
      walk: { ...score, ...people },
      engine: { ...score, ...people },
      engine_with_people: {
        ...score,
        people_overload_minutes: 0,
        people_overloaded_orders: 0,
        people_waiting_orders: 4,
        no_crew_hours_orders: 1,
      },
    })
    run.comparison_with_people = { ...run.comparison!, moved: 5, started_later: 5 }
    const wrapper = mountPanel({ mode: 'shadow', latest: run })

    expect(wrapper.find('[data-testid="shadow-moved-people"]').text()).toBe(
      'With people: 5 of 40 orders scheduled differently.',
    )
    expect(wrapper.text()).toContain('With People')
    expect(wrapper.text()).toContain('People hours short (h)')
    expect(wrapper.text()).toContain('1.5')
    expect(wrapper.text()).toContain('Orders waiting for people')
  })

  it('shows neither the third column nor the people rows for a run before people', () => {
    const wrapper = mountPanel({ mode: 'shadow', latest: makeRun() })

    expect(wrapper.text()).not.toContain('With People')
    expect(wrapper.text()).not.toContain('People hours short')
    expect(wrapper.find('[data-testid="shadow-moved-people"]').exists()).toBe(false)
  })

  it('names a failed run with people beside the run without them', () => {
    const run = makeRun({
      engine_with_people: null,
      comparison_with_people: null,
      failure_with_people: { kind: 'time_budget', order_ids: [] },
    })
    const wrapper = mountPanel({ mode: 'shadow', latest: run })

    expect(wrapper.find('[data-testid="shadow-failure-people"]').text()).toBe(
      'With people: The engine ran out of its time budget; the current dates stand.',
    )
    expect(wrapper.find('[data-testid="shadow-moved"]').exists()).toBe(true)
  })

  it('names a failed run and keeps the last run visible once the comparison is off', () => {
    const failed = makeRun({
      engine: null,
      comparison: null,
      failure: { kind: 'deadlock', order_ids: [4, 7] },
    })
    const wrapper = mountPanel({ mode: 'current', latest: failed })

    expect(wrapper.find('[data-testid="shadow-failure"]').text()).toBe(
      'The engine could not schedule 2 orders that wait on each other; the current dates stand.',
    )
    expect(wrapper.text()).toContain('The shadow comparison is off')
    expect(wrapper.find('[data-testid="shadow-moved"]').exists()).toBe(false)
  })
})
