import { describe, it, expect, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import { defineComponent } from 'vue'

// Thumbnails and the source material cache read through the shared axios
// instance, which answers nothing here.
const { apiGet } = vi.hoisted(() => ({
  apiGet: vi.fn<(url: string) => Promise<unknown>>().mockResolvedValue({ data: [] }),
}))
vi.mock('@/core/api', () => ({ default: { get: apiGet } }))

import { Permission } from '@/core/auth/permissions'
import { useHostStore } from '@/core/host/stores/hostStore'
import { useCurrentUserStore } from '@/core/stores/currentUserStore'
import { mountWithApp } from '@/test-utils/mountWithApp'
import { makeLotResponse } from '@/test-utils/factories/lot'
import { makeProductionOrderResponse } from '@/test-utils/factories/productionOrder'
import { makeUserResponse } from '@/test-utils/factories/user'
import ProductionOrdersTable from '../ProductionOrdersTable.vue'
import { useProductionOrdersListStore } from '../../stores/productionOrdersListStore'
import { useProductionOrdersFiltersStore } from '../../stores/productionOrdersFiltersStore'
import { useProductionQueueStore } from '../../../stores/productionQueueStore'

import type { ProductionOrderResponse } from '../../../types/productionOrdersResponse'
import type { LotResponse } from '../../../types/productionLotsResponse'

function rowActions(order: ProductionOrderResponse) {
  return { order, lot: null, canWrite: true, canManage: true }
}

function mountTable(orders: ProductionOrderResponse[], lots: LotResponse[]) {
  const pinia = createPinia()
  setActivePinia(pinia)
  const store = useProductionOrdersListStore()
  store.items = orders
  store.total = orders.length
  store.lotsById = new Map(lots.map((lot) => [lot.id, lot]))
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/:p(.*)*', component: defineComponent({ template: '<div />' }) }],
  })
  return mountWithApp(ProductionOrdersTable, {
    pinia,
    props: { first: 0, rows: 25, rowActions },
    global: { plugins: [router] },
  })
}

const LOT = makeLotResponse({ id: 1, project_number: 'P-100', project_customer: 'Acme' })
const OTHER_LOT = makeLotResponse({ id: 2, project_number: 'P-200', project_customer: 'Globex' })

const EVIDENCE = {
  id: 9,
  production_order_id: 5,
  file_name: 'report.pdf',
  mime_type: 'application/pdf',
  category: 'measurement_report',
}

describe('ProductionOrdersTable', () => {
  it('shows an order with its lot, project, customer, machine and readiness', async () => {
    const wrapper = mountTable(
      [
        makeProductionOrderResponse({
          production_order_number: 'PO-7',
          lot_number: 'L-7',
          machine_internal_name: 'MILL-1',
          ready_to_start: true,
        }),
      ],
      [LOT],
    )
    await flushPromises()

    const text = wrapper.text()
    expect(text).toContain('PO-7')
    expect(text).toContain('L-7')
    expect(text).toContain('P-100')
    expect(text).toContain('Acme')
    expect(text).toContain('MILL-1')
    expect(text).toContain('Ready')
  })

  it('marks only the orders the server calls late for their delivery', async () => {
    const wrapper = mountTable(
      [
        makeProductionOrderResponse({ id: 1, planned_start: '2020-01-01T08:00:00Z' }),
        makeProductionOrderResponse({
          id: 2,
          planned_start: '2099-01-01T08:00:00Z',
          delivery_late: true,
          delivery_target_date: '2098-12-31',
          delivery_days_late: 1,
        }),
      ],
      [LOT],
    )
    await flushPromises()

    const tags = wrapper.findAll('[data-testid="order-row-delivery-late"]')
    expect(tags).toHaveLength(1)
    expect(tags[0]!.text()).toBe('Delivery Late')
  })

  it('marks a committed order without a planned start that missed its day', async () => {
    const wrapper = mountTable(
      [
        makeProductionOrderResponse({
          committed: true,
          committed_day: '2020-01-01',
          committed_day_late: true,
        }),
      ],
      [LOT],
    )
    await flushPromises()

    expect(wrapper.find('.committed-mark--late').exists()).toBe(true)
  })

  it('heads each group with its label', async () => {
    const wrapper = mountTable(
      [
        makeProductionOrderResponse({ id: 1, lot_id: 1 }),
        makeProductionOrderResponse({ id: 2, lot_id: 2 }),
      ],
      [LOT, OTHER_LOT],
    )
    useProductionOrdersFiltersStore().setGroupBy('project')
    await flushPromises()

    const headers = wrapper.findAll('[data-testid="orders-group-header"]').map((h) => h.text())
    expect(headers).toEqual(['P-100 · Acme', 'P-200 · Globex'])
  })

  it('hides the actions until the views bar shows them', async () => {
    const wrapper = mountTable([makeProductionOrderResponse()], [LOT])
    await flushPromises()
    expect(wrapper.find('[data-testid="order-row-start"]').exists()).toBe(false)

    useProductionOrdersFiltersStore().toggleShowActions()
    await flushPromises()

    expect(wrapper.find('[data-testid="order-row-start"]').exists()).toBe(true)
  })

  it('shows the lot under the order number and the mass under the material', async () => {
    const wrapper = mountTable(
      [
        makeProductionOrderResponse({
          production_order_number: 'PO-7',
          lot_number: 'L-7',
          made_item_material: 'S235',
          made_item_mass: 2500,
        }),
      ],
      [LOT],
    )
    await flushPromises()

    expect(wrapper.find('[data-testid="order-row-lot"]').text()).toBe('L-7')
    expect(wrapper.find('[data-testid="order-row-mass"]').text()).toContain('2.50')
    const headers = wrapper.findAll('th').map((h) => h.text())
    expect(headers).not.toContain('Lot')
    expect(headers).not.toContain('Mass')
    expect(headers).toEqual(
      expect.arrayContaining(['State', 'Priority', 'Pcs', 'Planned Start', 'Planned End']),
    )
  })

  it('shows a scheduling warning in the cell it concerns, not in the status', async () => {
    const wrapper = mountTable(
      [
        makeProductionOrderResponse({
          estimated_duration_minutes: 90,
          conflicts: ['estimate_from_time_budget'],
        }),
      ],
      [LOT],
    )
    await flushPromises()

    const warned = wrapper
      .findAll('[data-testid="order-cell-value"]')
      .filter((cell) => cell.classes().includes('cell-warning--warn'))
    expect(warned).toHaveLength(1)
    expect(warned[0]?.text()).toContain('1 h 30 min')
  })

  it('opens the order on a row click', async () => {
    const order = makeProductionOrderResponse({ id: 42 })
    const wrapper = mountTable([order], [LOT])
    await flushPromises()

    await wrapper.find('tbody tr').trigger('click')

    expect(wrapper.emitted('open')?.[0]?.[0]).toMatchObject({ id: 42 })
  })

  it('dims only the row whose action waits on the server, with a spinner', async () => {
    const wrapper = mountTable(
      [makeProductionOrderResponse({ id: 1 }), makeProductionOrderResponse({ id: 2 })],
      [LOT],
    )
    useProductionQueueStore().busyOrderIds = new Set([2])
    await flushPromises()

    const rows = wrapper.findAll('tbody tr')
    expect(rows.map((row) => row.classes('order-row--busy'))).toEqual([false, true])
    expect(wrapper.findAll('[data-testid="order-row-busy"]')).toHaveLength(1)
    expect(rows[1]!.find('[data-testid="order-row-busy"]').exists()).toBe(true)
  })

  it('ends with the documents and, for people who may inspect, the evidence', async () => {
    apiGet.mockImplementation((url: string) =>
      Promise.resolve({ data: url === '/production-orders-files/' ? [EVIDENCE] : [] }),
    )
    const wrapper = mountTable([makeProductionOrderResponse({ id: 5 })], [LOT])
    useHostStore().storageEnabled = true
    const userStore = useCurrentUserStore()
    userStore.user = makeUserResponse()
    await flushPromises()
    const headers = () =>
      wrapper
        .findAll('thead tr:first-child th')
        .map((h) => h.text())
        .filter(Boolean)

    expect(headers().at(-1)).toBe('Documents')

    userStore.user = makeUserResponse({ permissions: [Permission.WRITE_INSPECTIONS] })
    await flushPromises()

    expect(headers().slice(-2)).toEqual(['Documents', 'Evidence'])
    const icon = wrapper.find('[data-testid="order-row-evidence"]')
    expect(icon.attributes('aria-label')).toContain('report.pdf')

    await icon.trigger('click')

    expect(wrapper.emitted('open')).toBeUndefined()
  })
})
