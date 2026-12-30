import { AxiosError, type AxiosResponse } from 'axios'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

import { useProductionLotsSelectionStore } from '../../stores/productionLotsSelectionStore'
import { useProductionLotsStore } from '../../../stores/productionLotsStore'

import type { ProductionMachineResponse } from '@/features/production-machines'
import type { MachinePoolResponse } from '@/features/production-machines'
import type { LotPositionResponse } from '../../../types/productionLotsResponse'
import type { SelectedItem } from '../../stores/productionLotsSelectionStore'
import { makePosition } from '../../__tests__/fixtures'

type PositionOrder = LotPositionResponse['production_orders'][number]

const { machinesFixture, poolsFixture } = vi.hoisted(() => {
  const machinesFixture: ProductionMachineResponse[] = [
    {
      id: 1,
      public_id: '11111111-1111-1111-1111-111111111111',
      archived: false,
      created: '2026-07-01',
      changed: null,
      changed_by_id: null,
      changed_by_full_name: '',
      internal_name: 'Mill A',
      vendor: 'Acme',
      model: 'M100',
      fabrication_method_ids: [1],
      fabrication_methods: [],
      max_part_dimension: null,
      is_qa_machine: false,
      note: null,
      creator_id: 1,
      creator_full_name: 'Alice',
      changes: [],
      active_orders: [],
      live_order_count: 0,
      open_downtime: null,
      status: 'down',
    },
  ]
  // Covers fabrication method 1 only (Mill A's): the auto-flow tests' "one
  // covering pool" fixture. Left out of currentPools by default so every
  // other test's machine-requiring positions still see "no covering pool",
  // same as before pools existed. Opted into explicitly per test.
  const poolsFixture: MachinePoolResponse[] = [
    {
      id: 9,
      public_id: '99999999-9999-9999-9999-999999999999',
      archived: false,
      created: '2026-07-01',
      changed: null,
      changed_by_id: null,
      changed_by_full_name: '',
      name: 'Mill Pool',
      machine_ids: [1],
      machines: [machinesFixture[0]!],
      note: null,
      creator_id: 1,
      creator_full_name: 'Alice',
      changes: [],
    },
  ]
  return { machinesFixture, poolsFixture }
})

let currentPools: MachinePoolResponse[] = []
let currentMachines: ProductionMachineResponse[] = machinesFixture

const postMock = vi
  .fn<(url: string, payload: unknown) => Promise<unknown>>()
  .mockResolvedValue({ data: {} })
const putMock = vi
  .fn<(url: string, payload: unknown) => Promise<unknown>>()
  .mockResolvedValue({ data: {} })

vi.mock('@/core/api', () => ({
  default: {
    get: vi.fn<(url: string) => Promise<unknown>>().mockImplementation((url: string) => {
      if (url === '/production-machine-pools/') {
        return Promise.resolve({
          data: { items: currentPools, total: currentPools.length, limit: 500, skip: 0 },
        })
      }
      return Promise.resolve({
        data: { items: currentMachines, total: currentMachines.length, limit: 200, skip: 0 },
      })
    }),
    post: (url: string, payload: unknown) => postMock(url, payload),
    put: (url: string, payload: unknown) => putMock(url, payload),
  },
}))

import LotsListManageProductionPanel from '../LotsListManageProductionPanel.vue'
import { mountWithApp } from '@/test-utils/mountWithApp'

function mountPanel() {
  const pinia = createPinia()
  setActivePinia(pinia)
  const wrapper = mountWithApp(LotsListManageProductionPanel, {
    pinia,
    global: {
      stubs: { RouterLink: true },
    },
  })
  return {
    wrapper,
    selectionStore: useProductionLotsSelectionStore(),
    lotsStore: useProductionLotsStore(),
  }
}

describe('LotsListManageProductionPanel', () => {
  beforeEach(() => {
    postMock.mockClear()
    putMock.mockClear()
    postMock.mockResolvedValue({ data: {} })
    putMock.mockResolvedValue({ data: {} })
    currentPools = []
    currentMachines = machinesFixture
  })

  it('shows the empty state when nothing is selected', () => {
    const { wrapper } = mountPanel()
    expect(wrapper.find('.empty-state').exists()).toBe(true)
  })

  it('offers no archived machine or pool as a target, since neither takes work', async () => {
    currentMachines = [
      ...machinesFixture,
      { ...machinesFixture[0]!, id: 2, internal_name: 'Old Mill', archived: true },
    ]
    currentPools = [...poolsFixture, { ...poolsFixture[0]!, id: 10, name: 'Old Pool', archived: true }]
    const { wrapper } = mountPanel()
    await flushPromises()

    const groups = wrapper.findComponent({ name: 'Select' }).props('options') as {
      items: { label: string }[]
    }[]
    expect(groups.flatMap((group) => group.items.map((item) => item.label))).toEqual([
      'Mill Pool',
      'Mill A',
    ])
  })

  it('assigns fresh-unassigned rows with the selected machine', async () => {
    const { wrapper, selectionStore, lotsStore } = mountPanel()
    lotsStore.triggerRefresh = vi.fn<() => void>()
    selectionStore.selectedMachine = machinesFixture[0]!
    await flushPromises()
    selectionStore.items = [
      {
        lotId: 1,
        lotNumber: 'LOT-1',
        projectId: 100,
        madeItemPartNumber: 'PN-1',
        position: makePosition({ id: 1, quantity: 7, quantity_remaining: 7 }),
      },
    ]
    await flushPromises()

    await wrapper.get('.panel-footer button').trigger('click')
    await flushPromises()

    expect(postMock).toHaveBeenCalledWith('/production-lots/1/positions/1/assign-internal', {
      orders: [{ machine_id: 1, quantity: 7 }],
    })
    expect(selectionStore.items).toHaveLength(0)
    expect(lotsStore.triggerRefresh).toHaveBeenCalled()
    expect(wrapper.emitted('assigned')).toHaveLength(1)
  })

  // Manual-only (no machine-requiring step): the auto-flow only ever
  // resolves a pool for a row that actually needs a machine, a manual
  // position keeps today's plain "queue without a machine" behaviour.
  it('queues without a machine when none is selected, for a manual-only position', async () => {
    const { wrapper, selectionStore } = mountPanel()
    selectionStore.items = [
      {
        lotId: 1,
        lotNumber: 'LOT-1',
        projectId: 100,
        madeItemPartNumber: 'PN-1',
        position: makePosition({
          id: 1,
          quantity: 7,
          quantity_remaining: 7,
          steps: [
            {
              ...makePosition().steps![0]!,
              fabrication_method_requires_machine: false,
            },
          ],
        }),
      },
    ]
    await flushPromises()

    await wrapper.get('.panel-footer button').trigger('click')
    await flushPromises()

    expect(postMock).toHaveBeenCalledWith('/production-lots/1/positions/1/assign-internal', {
      orders: [{ machine_id: null, quantity: 7 }],
    })
  })

  it('auto-flow: shows the resolved-pool tag and submits machine_pool_id when no target is picked', async () => {
    currentPools = poolsFixture
    const { wrapper, selectionStore } = mountPanel()
    selectionStore.items = [
      {
        lotId: 1,
        lotNumber: 'LOT-1',
        projectId: 100,
        madeItemPartNumber: 'PN-1',
        position: makePosition({ id: 1, quantity: 7, quantity_remaining: 7 }),
      },
    ]
    await flushPromises()

    const row = wrapper.get('.row-card')
    expect(row.text()).toContain('Mill Pool')
    expect(row.classes()).not.toContain('row-card--disabled')

    await wrapper.get('.panel-footer button').trigger('click')
    await flushPromises()

    expect(postMock).toHaveBeenCalledWith('/production-lots/1/positions/1/assign-internal', {
      orders: [{ machine_pool_id: 9, quantity: 7 }],
    })
    expect(selectionStore.items).toHaveLength(0)
  })

  it('auto-flow: disables and excludes from submit a row no pool covers', async () => {
    const { wrapper, selectionStore } = mountPanel()
    selectionStore.items = [
      {
        lotId: 1,
        lotNumber: 'LOT-1',
        projectId: 100,
        madeItemPartNumber: 'PN-1',
        position: makePosition({ id: 1, quantity: 7, quantity_remaining: 7 }),
      },
    ]
    await flushPromises()

    const row = wrapper.get('.row-card')
    expect(row.classes()).toContain('row-card--disabled')
    expect(row.find('.no-pool-icon').exists()).toBe(true)

    await wrapper.get('.panel-footer button').trigger('click')
    await flushPromises()

    expect(postMock).not.toHaveBeenCalled()
    // Stays in the list, not silently dropped.
    expect(selectionStore.items).toHaveLength(1)
  })

  it("routes an already-internal row's unassigned orders to the selected machine", async () => {
    const { wrapper, selectionStore } = mountPanel()
    selectionStore.selectedMachine = machinesFixture[0]!
    await flushPromises()
    selectionStore.items = [
      {
        lotId: 1,
        lotNumber: 'LOT-1',
        projectId: 100,
        madeItemPartNumber: 'PN-1',
        position: makePosition({
          id: 1,
          kind: 'internal',
          production_orders: [
            {
              id: 20,
              production_order_number: 'PO-20',
              edit_version: 0,
              status: 'queued',
              priority: 'normal',
              quantity: 5,
              quantity_completed: 0,
              machine_id: null,
              machine_internal_name: '',
              machine_pool_id: null,
              machine_pool_name: '',
              conflicts: ['no_machine_assigned'],
              planned_start: null,
              planned_end: null,
              actual_start: null,
              actual_end: null,
            },
          ],
        }),
      },
    ]
    await flushPromises()

    expect(wrapper.text()).toContain('PO-20')

    await wrapper.get('.panel-footer button').trigger('click')
    await flushPromises()

    expect(putMock).toHaveBeenCalledWith('/production-orders/20/machine', { machine_id: 1 })
    expect(selectionStore.items).toHaveLength(0)
  })

  it('keeps the checked rows a first target covers and drops the others', async () => {
    const { wrapper, selectionStore } = mountPanel()
    const milled = makePosition({ id: 1 })
    const turned = makePosition({
      id: 2,
      steps: milled.steps!.map(
        (step) => ({ ...step, fabrication_method_id: 2 }) as typeof step,
      ),
    })
    selectionStore.items = [milled, turned].map((position) => ({
      lotId: 1,
      lotNumber: 'LOT-1',
      projectId: 100,
      madeItemPartNumber: 'PN-1',
      position,
    }))
    await flushPromises()

    const targetSelect = wrapper.findComponent({ name: 'Select' })
    await targetSelect.vm.$emit('update:modelValue', `machine:${machinesFixture[0]!.id}`)
    await flushPromises()
    expect(selectionStore.items.map((item) => item.position.id)).toEqual([1])

    await targetSelect.vm.$emit('update:modelValue', null)
    await flushPromises()
    expect(selectionStore.items.map((item) => item.position.id)).toEqual([1])
  })

  it('clears the batch when another machine replaces the selected one', async () => {
    currentMachines = [...machinesFixture, { ...machinesFixture[0]!, id: 2, internal_name: 'Mill B' }]
    const { wrapper, selectionStore } = mountPanel()
    await flushPromises()
    selectionStore.selectedMachine = currentMachines[1]!
    await flushPromises()
    selectionStore.items = [
      {
        lotId: 1,
        lotNumber: 'LOT-1',
        projectId: 100,
        madeItemPartNumber: 'PN-1',
        position: makePosition({ id: 1 }),
      },
    ]
    await flushPromises()
    expect(selectionStore.items).toHaveLength(1)

    const targetSelect = wrapper.findComponent({ name: 'Select' })
    await targetSelect.vm.$emit('update:modelValue', `machine:${machinesFixture[0]!.id}`)
    await flushPromises()

    expect(selectionStore.selectedMachine).toEqual(machinesFixture[0])
    expect(selectionStore.items).toHaveLength(0)
  })

  it('keeps failed rows and reports an error on partial failure', async () => {
    // Both rows need a resolvable pool to actually reach the API call;
    // without one they'd be excluded from submit entirely, which
    // would make this test's failure/success split meaningless.
    currentPools = poolsFixture
    postMock.mockImplementation((url: string) =>
      url.includes('/positions/1/')
        ? Promise.reject(new Error('boom'))
        : Promise.resolve({ data: {} }),
    )
    const { wrapper, selectionStore } = mountPanel()
    selectionStore.items = [
      {
        lotId: 1,
        lotNumber: 'LOT-1',
        projectId: 100,
        madeItemPartNumber: 'PN-1',
        position: makePosition({ id: 1 }),
      },
      {
        lotId: 1,
        lotNumber: 'LOT-1',
        projectId: 100,
        madeItemPartNumber: 'PN-1',
        position: makePosition({ id: 2, sequence: 2 }),
      },
    ]
    await flushPromises()

    await wrapper.get('.panel-footer button').trigger('click')
    await flushPromises()

    expect(selectionStore.items).toHaveLength(1)
    expect(selectionStore.items[0]!.position.id).toBe(1)
    expect(wrapper.find('[data-testid="manage-production-error"]').exists()).toBe(true)
    expect(wrapper.emitted('assigned')).toBeUndefined()
  })

  function order(id: number, overrides: Partial<PositionOrder> = {}): PositionOrder {
    return {
      id,
      production_order_number: `PO-${id}`,
      status: 'queued',
      quantity: 5,
      machine_id: null,
      machine_pool_id: null,
      conflicts: ['no_machine_assigned'],
      ...overrides,
    } as PositionOrder
  }

  function row(position: LotPositionResponse): SelectedItem {
    return {
      lotId: 1,
      lotNumber: 'LOT-1',
      projectId: 100,
      madeItemPartNumber: 'PN-1',
      position,
    }
  }

  const routed = (id: number, orders: PositionOrder[]) =>
    makePosition({ id, sequence: id, kind: 'internal', production_orders: orders })
  const manual = (id: number) => {
    const position = makePosition({ id, sequence: id })
    const steps = position.steps!.map(
      (step) => ({ ...step, fabrication_method_requires_machine: false }) as typeof step,
    )
    return { ...position, steps }
  }
  const assignButton = (wrapper: ReturnType<typeof mountPanel>['wrapper']) =>
    wrapper.get<HTMLButtonElement>('.panel-footer button').element
  const reasons = (wrapper: ReturnType<typeof mountPanel>['wrapper']) =>
    wrapper.findAll('[data-testid="manage-production-row-reason"]').map((r) => r.text())

  it('does not count a row that sent nothing and keeps it selected', async () => {
    const { wrapper, selectionStore } = mountPanel()
    selectionStore.items = [row(routed(1, [order(20)])), row(manual(2))]
    await flushPromises()

    expect(reasons(wrapper)).toEqual(['This order needs a machine. Choose a machine as target.'])
    assignButton(wrapper).click()
    await flushPromises()

    expect(putMock).not.toHaveBeenCalled()
    expect(postMock).toHaveBeenCalledOnce()
    expect(selectionStore.items.map((item) => item.position.id)).toEqual([1])
    expect(wrapper.emitted('assigned')).toBeUndefined()
  })

  it('disables Assign and says why when no row can be sent', async () => {
    const { wrapper, selectionStore } = mountPanel()
    selectionStore.items = [row(routed(1, [order(20)]))]
    await flushPromises()

    expect(assignButton(wrapper).disabled).toBe(true)
    expect(wrapper.get('[data-testid="manage-production-blocked"]').text()).toContain(
      'Nothing can be assigned yet.',
    )

    selectionStore.selectedMachine = machinesFixture[0]!
    await flushPromises()
    expect(assignButton(wrapper).disabled).toBe(false)
    expect(wrapper.find('[data-testid="manage-production-blocked"]').exists()).toBe(false)
  })

  it('shows the reason of a failed row in that row until the target changes', async () => {
    const refused = new AxiosError('Conflict')
    refused.response = {
      status: 409,
      data: { detail: 'English detail', code: 'ProductionMachineArchivedError' },
    } as AxiosResponse
    postMock.mockRejectedValue(refused)
    const { wrapper, selectionStore } = mountPanel()
    selectionStore.selectedMachine = machinesFixture[0]!
    await flushPromises()
    selectionStore.items = [row(makePosition({ id: 1 }))]
    await flushPromises()

    assignButton(wrapper).click()
    await flushPromises()

    expect(reasons(wrapper)[0]).toContain('This machine was archived in the meantime')
    expect(wrapper.text()).toContain('Not assigned: LOT-1 #1. Each row says why.')
    selectionStore.selectedMachine = null
    await flushPromises()
    expect(wrapper.text()).not.toContain('Not assigned')
  })

  it('keeps a refused row when another machine that covers it is chosen', async () => {
    currentMachines = [...machinesFixture, { ...machinesFixture[0]!, id: 2, internal_name: 'Mill B' }]
    postMock.mockRejectedValue(new AxiosError('Conflict'))
    const { wrapper, selectionStore } = mountPanel()
    await flushPromises()
    selectionStore.selectedMachine = currentMachines[0]!
    await flushPromises()
    selectionStore.items = [row(makePosition({ id: 1 }))]
    await flushPromises()
    assignButton(wrapper).click()
    await flushPromises()

    await wrapper.findComponent({ name: 'Select' }).vm.$emit('update:modelValue', 'machine:2')
    await flushPromises()

    expect(selectionStore.items.map((item) => item.position.id)).toEqual([1])
    expect(wrapper.text()).not.toContain('Not assigned')
    expect(assignButton(wrapper).disabled).toBe(false)
  })

  it('keeps a row whose second order failed and still refreshes', async () => {
    putMock.mockImplementation((url: string) =>
      url.includes('/21/') ? Promise.reject(new Error('boom')) : Promise.resolve({ data: {} }),
    )
    const { wrapper, selectionStore, lotsStore } = mountPanel()
    const refresh = vi.fn<() => void>()
    lotsStore.triggerRefresh = refresh
    const forget = vi.spyOn(selectionStore, 'forgetLot')
    selectionStore.selectedMachine = machinesFixture[0]!
    await flushPromises()
    selectionStore.items = [row(routed(1, [order(20), order(21)]))]
    await flushPromises()

    assignButton(wrapper).click()
    await flushPromises()

    expect(refresh).toHaveBeenCalledOnce()
    expect(forget).toHaveBeenCalledWith(1)
    // The order that got there is not sent again.
    expect(selectionStore.items[0]!.position.production_orders.map((o) => o.id)).toEqual([21])
    expect(wrapper.emitted('assigned')).toBeUndefined()
  })

  it('gives an inspection order without a machine to a QA machine', async () => {
    const { wrapper, selectionStore } = mountPanel()
    selectionStore.selectedMachine = { ...machinesFixture[0]!, id: 7, is_qa_machine: true }
    await flushPromises()
    const position = routed(1, [order(30, { conflicts: [] })])
    const steps = [{ ...position.steps![0]!, role: 'inspection' }] as LotPositionResponse['steps']
    selectionStore.items = [row({ ...position, quantity_remaining: 0, actions: [], steps })]
    await flushPromises()

    assignButton(wrapper).click()
    await flushPromises()

    expect(putMock).toHaveBeenCalledWith('/production-orders/30/machine', { machine_id: 7 })
    expect(wrapper.emitted('assigned')).toHaveLength(1)
  })
})
