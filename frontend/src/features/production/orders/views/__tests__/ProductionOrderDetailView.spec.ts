import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { flushPromises, type VueWrapper } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ConfirmationService from 'openvue/confirmationservice'
import Tooltip from 'openvue/tooltip'
import { AxiosError } from 'axios'

import { mountWithApp } from '@/test-utils/mountWithApp'
import { LiveResource } from '@/core/realtime/resources'
import {
  RouteStub,
  makeLotResponse,
  makeProductionOrderResponse,
  makeTestRouter,
} from '@/test-utils/factories'

import type { LiveSignal } from '@/core/realtime/types'

const getProductionOrderMock = vi.fn<(...args: unknown[]) => Promise<unknown>>()
vi.mock('../../../lots/api/getProductionOrder', () => ({
  getProductionOrder: (...args: unknown[]) => getProductionOrderMock(...args),
}))

const liveHandlers = new Map<string, Set<(signal: LiveSignal) => void>>()
vi.mock('@/core/realtime/liveStore', () => ({
  useLiveStore: () => ({
    reconnectCount: 0,
    on: (resource: string, handler: (signal: LiveSignal) => void) => {
      const handlers = liveHandlers.get(resource) ?? new Set()
      liveHandlers.set(resource, handlers.add(handler))
      return () => handlers.delete(handler)
    },
  }),
}))

const getLotMock = vi.fn<(id: number) => Promise<unknown>>()
vi.mock('../../../api/getLot', () => ({ getLot: (id: number) => getLotMock(id) }))
vi.mock('@/core/api', () => ({
  default: { get: () => Promise.resolve({ data: { items: [], total: 0 } }) },
}))

import ProductionOrderDetailView from '../ProductionOrderDetailView.vue'

const makeOrder = makeProductionOrderResponse

function notFoundError() {
  const error = new AxiosError('Not Found')
  error.response = { status: 404 } as AxiosError['response']
  return error
}

function makeRouter() {
  return makeTestRouter([
    {
      path: '/production/orders/:id(\\d+)',
      name: 'ProductionOrderDetail',
      component: ProductionOrderDetailView,
    },
    { path: '/production/orders', component: RouteStub },
    { path: '/production/lots/:id(\\d+)', component: RouteStub },
    { path: '/production/machines/:id(\\d+)', component: RouteStub },
    { path: '/workspace/projects/:id(\\d+)', component: RouteStub },
    { path: '/procurement/orders/:id(\\d+)', name: 'OrderDetail', component: RouteStub },
  ])
}

const mounted: VueWrapper[] = []

async function mountView(id = '1') {
  const pinia = createPinia()
  setActivePinia(pinia)

  const router = makeRouter()
  await router.push(`/production/orders/${id}`)
  await router.isReady()

  const wrapper = mountWithApp(ProductionOrderDetailView, {
    pinia,
    global: {
      plugins: [router, ConfirmationService],
      directives: { tooltip: Tooltip },
    },
  })
  mounted.push(wrapper)
  await flushPromises()
  await flushPromises()
  return { wrapper, router }
}

describe('ProductionOrderDetailView', () => {
  beforeEach(() => {
    getProductionOrderMock.mockReset()
    getProductionOrderMock.mockResolvedValue(makeOrder())
    getLotMock.mockReset()
    getLotMock.mockResolvedValue(makeLotResponse())
  })

  afterEach(() => {
    mounted.splice(0).forEach((wrapper) => wrapper.unmount())
    liveHandlers.clear()
  })

  it('shows the info bar with the production order number', async () => {
    getProductionOrderMock.mockResolvedValue(makeOrder({ production_order_number: 'PO-42' }))

    const { wrapper } = await mountView()

    expect(wrapper.text()).toContain('PO-42')
    expect(wrapper.text()).toContain('Queued')
  })

  it('shows the not-found screen on a 404', async () => {
    getProductionOrderMock.mockRejectedValue(notFoundError())

    const { wrapper } = await mountView('999')

    expect(wrapper.text()).toContain('This production order does not exist.')
  })

  it('shows the load-error screen on a non-404 error', async () => {
    getProductionOrderMock.mockRejectedValue(new Error('network down'))

    const { wrapper } = await mountView()

    expect(wrapper.text()).toContain('The production order could not be loaded.')
  })

  it('navigates back to the production orders', async () => {
    const { wrapper, router } = await mountView()

    const back = wrapper.findAll('button').find((b) => b.text() === 'Back to Production Orders')
    expect(back).toBeTruthy()
    await back!.trigger('click')
    await flushPromises()

    expect(router.currentRoute.value.path).toBe('/production/orders')
  })

  it('links to the order\'s lot', async () => {
    getProductionOrderMock.mockResolvedValue(makeOrder({ lot_id: 55, lot_number: 'L-55' }))

    const { wrapper } = await mountView()

    const lotLink = wrapper.findAll('a').find((a) => a.text().includes('L-55'))
    expect(lotLink).toBeTruthy()
    expect(lotLink!.attributes('href')).toBe('/production/lots/55')
  })

  it('links the project, the purchase order of the source and the machine', async () => {
    getLotMock.mockResolvedValue(
      makeLotResponse({
        project_id: 12,
        project_number: 'P-12',
        source_item_id: 3,
        source_label: 'Round 40',
        source_order_id: 9,
        source_order_number: 'ORD-9',
      }),
    )
    getProductionOrderMock.mockResolvedValue(
      makeOrder({ machine_id: 4, machine_internal_name: 'Mill 4' }),
    )

    const { wrapper } = await mountView()

    const hrefs = wrapper.findAll('a').map((a) => a.attributes('href'))
    expect(hrefs).toContain('/workspace/projects/12')
    expect(hrefs).toContain('/procurement/orders/9')
    expect(hrefs).toContain('/production/machines/4')
    expect(wrapper.get('[data-testid="order-source-link"]').text()).toBe('Round 40')
  })

  it('shows the order without its lot when only the lot fails to load', async () => {
    getLotMock.mockRejectedValue(new Error('network down'))

    const { wrapper } = await mountView()

    expect(wrapper.text()).toContain('The lot of this order could not be loaded')
    expect(wrapper.text()).toContain('PO-1')
  })

  it('lists the pauses with their cause', async () => {
    getProductionOrderMock.mockResolvedValue(
      makeOrder({
        status: 'paused',
        interruptions: [
          {
            paused_at: '2026-07-01T08:00:00',
            resumed_at: '2026-07-01T08:30:00',
            paused_operator_id: 1,
            pause_cause: null,
            reason: 'lot_hold',
          },
        ],
      }),
    )

    const { wrapper } = await mountView()

    expect(wrapper.text()).toContain('The lot is on hold.')
    expect(wrapper.text()).toContain('30 min')
  })

  it('refetches the order on its own live signal only', async () => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] })
    try {
      const { wrapper } = await mountView()
      getProductionOrderMock.mockResolvedValue(makeOrder({ status: 'completed' }))
      const signal = (id: number) =>
        liveHandlers
          .get(LiveResource.PRODUCTION_ORDERS)
          ?.forEach((handler) =>
            handler({
              resource: LiveResource.PRODUCTION_ORDERS,
              id,
              action: 'updated',
              actor_id: null,
            }),
          )

      signal(77)
      await vi.advanceTimersByTimeAsync(1000)
      expect(getProductionOrderMock).toHaveBeenCalledTimes(1)

      signal(1)
      await vi.advanceTimersByTimeAsync(1000)
      await flushPromises()
      expect(getProductionOrderMock).toHaveBeenCalledTimes(2)
      expect(wrapper.text()).toContain('Completed')
    } finally {
      vi.useRealTimers()
    }
  })
})
