import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'

import { mountWithApp } from '@/test-utils/mountWithApp'
import { makeTestRouter } from '@/test-utils/factories'

import type { ProductionMachineResponse } from '@/features/production-machines'
import type { ProductionOrderResponse } from '../../../types/productionOrdersResponse'

const machine = (id: number, archived: boolean) =>
  ({ id, archived, internal_name: `Mill ${id}` }) as ProductionMachineResponse

let poolMachines: ProductionMachineResponse[] = []

vi.mock('@/features/production-machines', () => ({
  getProductionMachines: vi.fn<() => Promise<unknown>>().mockResolvedValue({ items: [], total: 0 }),
  getMachinePools: async () => ({ items: [{ id: 4, machines: poolMachines }] }),
}))

import ProductionOrderStartDialog from '../ProductionOrderStartDialog.vue'

afterEach(() => {
  document.body.innerHTML = ''
})

async function openWith(machines: ProductionMachineResponse[]) {
  poolMachines = machines
  const wrapper = mountWithApp(ProductionOrderStartDialog, {
    attachTo: document.body,
    props: {
      visible: false,
      order: { id: 1, machine_id: null, machine_pool_id: 4, machine_pool_name: 'Mills' } as ProductionOrderResponse,
    },
    global: { plugins: [makeTestRouter()] },
  })
  await wrapper.setProps({ visible: true })
  await flushPromises()
  return wrapper
}

describe('ProductionOrderStartDialog', () => {
  it('disables an archived machine and says why as text', async () => {
    const wrapper = await openWith([machine(2, true), machine(1, false)])

    const select = wrapper.findComponent({ name: 'Select' })
    const disabled = select.props('optionDisabled') as (m: ProductionMachineResponse) => boolean
    const options = select.props('options') as ProductionMachineResponse[]
    expect(options.map((m) => [m.id, disabled(m)])).toEqual([
      [1, false],
      [2, true],
    ])
    expect(document.body.textContent).toContain('Archived machines take no new work.')
    wrapper.unmount()
  })

  it('tells who can help when every machine of the pool is archived', async () => {
    const wrapper = await openWith([machine(1, true), machine(2, true)])
    expect(document.body.textContent).toContain('Every machine of this pool is archived.')
    wrapper.unmount()
  })

  it('says nothing about archived machines when there are none', async () => {
    const wrapper = await openWith([machine(1, false)])
    expect(document.body.textContent).not.toContain('rchived')
    wrapper.unmount()
  })
})
