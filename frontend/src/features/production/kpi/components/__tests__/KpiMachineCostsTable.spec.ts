import { describe, expect, it } from 'vitest'

import { mountWithApp } from '@/test-utils/mountWithApp'

import KpiMachineCostsTable from '../KpiMachineCostsTable.vue'

describe('KpiMachineCostsTable', () => {
  it('shows a column per month and leaves a month without work empty', () => {
    const month = { month: '2026-04-01', machine: 6200, labour: 4800, total: 11000 }
    const wrapper = mountWithApp(KpiMachineCostsTable, {
      props: {
        costs: {
          months: ['2026-03-01', '2026-04-01'],
          rows: [
            { machine_id: 1, machine_name: 'MILL', months: [month], machine: 6200, labour: 4800, total: 11000 },
            { machine_id: null, machine_name: null, months: [], machine: 0, labour: 0, total: 0 },
          ],
          uncosted_orders: 2,
        },
      },
    })

    expect(wrapper.findAll('th').map((th) => th.text())).toEqual([
      'Machine',
      'Total',
      'Mar 2026',
      'Apr 2026',
    ])
    const rows = wrapper.findAll('tbody tr')
    const first = rows[0]!.findAll('td').map((td) => td.text())
    expect(first[2]).toBe('')
    expect(first[3]).toContain('€110.00')
    expect(first[3]).toContain('€62.00 +')
    expect(rows[1]!.text()).toContain('Without a machine')
    expect(wrapper.text()).toContain('2 completed orders have no costs yet.')
  })

  it('says when there is nothing in the period', () => {
    const wrapper = mountWithApp(KpiMachineCostsTable, { props: { costs: null } })

    expect(wrapper.text()).toContain('No costs in this period.')
  })
})
