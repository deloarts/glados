import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'

import { mountWithApp } from '@/test-utils/mountWithApp'

import type { MachinePoolResponse } from '../../types/machinePoolsResponse'
import type { ProductionMachineResponse } from '../../types/productionMachinesResponse'

const machine = (id: number, archived: boolean) =>
  ({ id, archived, internal_name: `Mill ${id}` }) as ProductionMachineResponse

vi.mock('../../api/getProductionMachines', () => ({
  getProductionMachines: async () => ({
    items: [machine(1, false), machine(2, true), machine(3, true)],
    total: 3,
  }),
}))

import MachinePoolFormDialog from '../MachinePoolFormDialog.vue'

afterEach(() => {
  document.body.innerHTML = ''
})

describe('MachinePoolFormDialog', () => {
  it('counts the archived members and offers no other archived machine', async () => {
    const wrapper = mountWithApp(MachinePoolFormDialog, {
      attachTo: document.body,
      props: { visible: false, pool: { id: 4, name: 'Mills', machine_ids: [1, 2] } as MachinePoolResponse },
    })
    await flushPromises()
    await wrapper.setProps({ visible: true })
    await flushPromises()

    expect(document.body.querySelector('[data-testid="pool-archived-members"]')?.textContent).toContain(
      '1 archived machine does not count for this pool.',
    )
    const select = wrapper.findComponent({ name: 'MultiSelect' })
    const disabled = select.props('optionDisabled') as (m: ProductionMachineResponse) => boolean
    const options = select.props('options') as ProductionMachineResponse[]
    expect(options.filter(disabled).map((m) => m.id)).toEqual([3])
    wrapper.unmount()
  })
})
