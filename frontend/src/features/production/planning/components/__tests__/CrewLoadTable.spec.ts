import { describe, it, expect } from 'vitest'
import { flushPromises } from '@vue/test-utils'

import { mountWithApp } from '@/test-utils/mountWithApp'

import CrewLoadTable from '../CrewLoadTable.vue'
import type { CrewLoadResponse } from '../../../types/scheduleBoardResponse'

const WEEK = '2026-03-02'

function makeLoad(overrides: Partial<CrewLoadResponse> = {}): CrewLoadResponse {
  return {
    weeks: [WEEK],
    crews: [
      {
        crew_id: 1,
        crew_name: 'Milling',
        rows: [
          {
            shift_id: 1,
            shift_name: 'Early',
            weeks: [{ week_start: WEEK, demand_minutes: 600, available_minutes: 2400 }],
          },
          {
            shift_id: null,
            shift_name: null,
            weeks: [{ week_start: WEEK, demand_minutes: 60, available_minutes: 0 }],
          },
        ],
        four_weeks_demand_minutes: 1200,
        four_weeks_available_minutes: 9600,
      },
    ],
    shop: [{ week_start: WEEK, demand_minutes: 660, available_minutes: 2400 }],
    shop_four_weeks_demand_minutes: 1260,
    shop_four_weeks_available_minutes: 9600,
    uncovered: [{ week_start: WEEK, demand_minutes: 0, available_minutes: 0 }],
    people_without_shift: [],
    ...overrides,
  }
}

describe('CrewLoadTable', () => {
  it('shows each crew per shift and week with its four-week total and the shop row', async () => {
    const wrapper = mountWithApp(CrewLoadTable, { props: { crewLoad: makeLoad() } })
    await flushPromises()

    const text = wrapper.text()
    expect(text).toContain('Milling')
    expect(text).toContain('Early')
    expect(text).toContain('10.0h / 40.0h')
    expect(text).toContain('Outside every shift')
    expect(text).toContain('20.0h / 160.0h')
    expect(text).toContain('Whole Shop')
    expect(text).not.toContain('No Crew Qualified')
  })

  it('colours demand outside every shift as over and lists uncovered demand', async () => {
    const wrapper = mountWithApp(CrewLoadTable, {
      props: {
        crewLoad: makeLoad({
          uncovered: [{ week_start: WEEK, demand_minutes: 120, available_minutes: 0 }],
        }),
      },
    })
    await flushPromises()

    expect(wrapper.findAll('.utilization-over').length).toBeGreaterThan(0)
    expect(wrapper.text()).toContain('No Crew Qualified')
  })

  it('names the people without a default shift', async () => {
    const wrapper = mountWithApp(CrewLoadTable, {
      props: { crewLoad: makeLoad({ people_without_shift: ['Ada Lovelace'] }) },
    })
    await flushPromises()

    expect(wrapper.find('[data-testid="people-without-shift"]').text()).toContain('Ada Lovelace')
  })
})
