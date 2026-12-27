import { describe, it, expect, vi, beforeEach } from 'vitest'
import { defineComponent, h } from 'vue'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

import { makeLotResponse, makeProductionOrderResponse } from '@/test-utils/factories'

import type { Pinia } from 'pinia'
import type { LotResponse } from '../../types/productionLotsResponse'
import type { OrderResponse } from '@/features/orders'

interface BulkOptions {
  withProductionOrders?: boolean
  signal?: AbortSignal
}

const getLotsBulkMock =
  vi.fn<(ids: Iterable<number>, options: BulkOptions) => Promise<LotResponse[]>>()
const getOrdersByIdsMock = vi.fn<(ids: number[]) => Promise<OrderResponse[]>>()

vi.mock('../../api/getLotsBulk', () => ({
  getLotsBulk: (ids: Iterable<number>, options: BulkOptions) => getLotsBulkMock(ids, options),
}))

vi.mock('@/features/orders', () => ({
  getOrdersByIds: (ids: number[]) => getOrdersByIdsMock(ids),
}))

// The live signals the schedule listens to, captured so a test can fire one.
const liveRefetches: { resources: string[]; refetch: () => unknown }[] = []
vi.mock('@/core/realtime/useLiveRefresh', () => ({
  useLiveRefresh: (resources: string[], refetch: () => unknown) => {
    liveRefetches.push({ resources, refetch })
  },
}))

import { useProductionQueueStore } from '../../stores/productionQueueStore'
import { useProductionSchedule } from '../useProductionSchedule'

// A view that only reads the schedule, so a spec can mount several on one
// page the way the dashboard mounts its summary and its todo list.
const ScheduleView = defineComponent({
  setup() {
    return useProductionSchedule()
  },
  render: () => h('div'),
})

let pinia: Pinia

function mountView() {
  return mount(ScheduleView, { global: { plugins: [pinia] } })
}

function idsOfCall(index: number): number[] {
  return [...getLotsBulkMock.mock.calls[index]![0]]
}

describe('useProductionSchedule', () => {
  beforeEach(() => {
    pinia = createPinia()
    setActivePinia(pinia)
    getLotsBulkMock.mockReset()
    getLotsBulkMock.mockImplementation(async (ids) => [...ids].map((id) => makeLotResponse({ id })))
    getOrdersByIdsMock.mockReset()
    getOrdersByIdsMock.mockResolvedValue([])
    liveRefetches.length = 0
  })

  it('reads the lots of the active orders in one bulk read', async () => {
    const store = useProductionQueueStore()
    store.orders = [
      makeProductionOrderResponse({ id: 1, lot_id: 10, status: 'queued' }),
      makeProductionOrderResponse({ id: 2, lot_id: 10, status: 'in_progress' }),
      makeProductionOrderResponse({ id: 3, lot_id: 20, status: 'queued' }),
      makeProductionOrderResponse({ id: 4, lot_id: 30, status: 'completed' }),
    ]

    const wrapper = mountView()
    await flushPromises()

    expect(getLotsBulkMock).toHaveBeenCalledTimes(1)
    expect(new Set(idsOfCall(0))).toEqual(new Set([10, 20]))
    expect([...wrapper.vm.lotsById.keys()].sort()).toEqual([10, 20])
    expect(wrapper.vm.complete).toBe(true)
    expect(wrapper.vm.loading).toBe(false)
  })

  it('shares one load between the views of a page and reloads once per change to the orders', async () => {
    const store = useProductionQueueStore()
    const summary = mountView()
    const todo = mountView()
    await flushPromises()

    // Both views mounted, but the empty orders need no request at all.
    expect(getLotsBulkMock).toHaveBeenCalledTimes(1)
    expect(idsOfCall(0)).toEqual([])

    store.orders = [makeProductionOrderResponse({ id: 1, lot_id: 10, status: 'queued' })]
    await flushPromises()

    expect(getLotsBulkMock).toHaveBeenCalledTimes(2)
    expect(summary.vm.lotsById.has(10)).toBe(true)
    expect(todo.vm.lotsById.has(10)).toBe(true)
  })

  it('keeps the lots when a change to the orders leaves the set of active lots as it was', async () => {
    const store = useProductionQueueStore()
    store.orders = [makeProductionOrderResponse({ id: 1, lot_id: 10, status: 'queued' })]
    const wrapper = mountView()
    await flushPromises()

    // A pause, a pin or a second order of the same lot: same lots.
    store.orders = [
      makeProductionOrderResponse({ id: 1, lot_id: 10, status: 'paused' }),
      makeProductionOrderResponse({ id: 2, lot_id: 10, status: 'queued' }),
    ]
    await flushPromises()
    expect(getLotsBulkMock).toHaveBeenCalledTimes(1)

    // A finished lot leaves the set and a new one joins it.
    store.orders = [makeProductionOrderResponse({ id: 3, lot_id: 20, status: 'queued' })]
    await flushPromises()
    expect(getLotsBulkMock).toHaveBeenCalledTimes(2)
    expect(wrapper.vm.lotsById.has(20)).toBe(true)
  })

  it('reloads the lots on a lot or purchase order signal', async () => {
    const store = useProductionQueueStore()
    store.orders = [makeProductionOrderResponse({ id: 1, lot_id: 10, status: 'queued' })]
    mountView()
    await flushPromises()

    expect(liveRefetches).toHaveLength(1)
    expect(liveRefetches[0]!.resources).toEqual(['production-lots', 'orders'])
    await liveRefetches[0]!.refetch()

    expect(getLotsBulkMock).toHaveBeenCalledTimes(2)
  })

  it('keeps the lots for the next visit once the last view unmounts, and re-reads them then', async () => {
    const store = useProductionQueueStore()
    store.orders = [makeProductionOrderResponse({ id: 1, lot_id: 10, status: 'queued' })]
    const first = mountView()
    const second = mountView()
    await flushPromises()

    first.unmount()
    store.orders = [makeProductionOrderResponse({ id: 1, lot_id: 11, status: 'queued' })]
    await flushPromises()
    // One view still shows the schedule, so it keeps up with the orders.
    expect(getLotsBulkMock).toHaveBeenCalledTimes(2)
    expect(second.vm.lotsById.has(11)).toBe(true)

    second.unmount()
    store.orders = [makeProductionOrderResponse({ id: 1, lot_id: 12, status: 'queued' })]
    await flushPromises()
    // Nobody shows the schedule, so nothing is read.
    expect(getLotsBulkMock).toHaveBeenCalledTimes(2)

    // A view mounted later shows the kept lots at once and re-reads them.
    const later = mountView()
    expect(later.vm.lotsById.has(11)).toBe(true)
    await flushPromises()
    expect(getLotsBulkMock).toHaveBeenCalledTimes(3)
    expect(later.vm.lotsById.has(12)).toBe(true)
  })

  it('drops the kept lots when the store holds no orders, as after a logout', async () => {
    const store = useProductionQueueStore()
    store.orders = [makeProductionOrderResponse({ id: 1, lot_id: 10, status: 'queued' })]
    const first = mountView()
    await flushPromises()
    first.unmount()

    store.orders = []
    const later = mountView()

    expect(later.vm.lotsById.size).toBe(0)
  })

  it('keeps the last lots after a failed reload and tries again on the next change', async () => {
    const store = useProductionQueueStore()
    store.orders = [makeProductionOrderResponse({ id: 1, lot_id: 10, status: 'queued' })]
    const wrapper = mountView()
    await flushPromises()

    getLotsBulkMock.mockRejectedValueOnce(new Error('offline'))
    store.orders = [makeProductionOrderResponse({ id: 1, lot_id: 11, status: 'queued' })]
    await flushPromises()

    expect(wrapper.vm.lotsById.has(10)).toBe(true)
    expect(wrapper.vm.loading).toBe(false)

    store.orders = [makeProductionOrderResponse({ id: 1, lot_id: 20, status: 'queued' })]
    await flushPromises()

    expect(getLotsBulkMock).toHaveBeenCalledTimes(3)
    expect(wrapper.vm.lotsById.has(20)).toBe(true)
  })

  it('stops a lots read that a newer one replaces or that no view waits for any more', async () => {
    // Like axios, a read under way rejects once its signal aborts.
    getLotsBulkMock.mockImplementation(
      (_ids, { signal }) =>
        new Promise((_resolve, reject) => {
          signal!.addEventListener('abort', () => reject(new Error('canceled')))
        }),
    )
    const signalOfCall = (index: number) => getLotsBulkMock.mock.calls[index]![1].signal!
    const store = useProductionQueueStore()
    store.orders = [makeProductionOrderResponse({ id: 1, lot_id: 10, status: 'queued' })]
    const wrapper = mountView()
    await flushPromises()
    expect(getLotsBulkMock.mock.calls[0]![1].withProductionOrders).toBe(false)

    store.orders = [makeProductionOrderResponse({ id: 2, lot_id: 20, status: 'queued' })]
    await flushPromises()
    expect(signalOfCall(0).aborted).toBe(true)
    expect(signalOfCall(1).aborted).toBe(false)
    expect(wrapper.vm.loading).toBe(true)

    wrapper.unmount()
    await flushPromises()
    expect(signalOfCall(1).aborted).toBe(true)
  })

  it('reads the ordered date of each external position from its order in one request', async () => {
    const store = useProductionQueueStore()
    store.orders = [makeProductionOrderResponse({ id: 1, lot_id: 10, status: 'queued' })]
    const lot = makeLotResponse({ id: 10 })
    const position = { ...lot.positions[0]!, id: 100, kind: 'external' as const, order_id: 55 }
    getLotsBulkMock.mockResolvedValue([{ ...lot, positions: [position] }])
    getOrdersByIdsMock.mockResolvedValue([
      { id: 55, ordered_date: '2026-12-01', items: [] } as unknown as OrderResponse,
    ])

    const wrapper = mountView()
    await flushPromises()

    expect(getOrdersByIdsMock).toHaveBeenCalledWith([55])
    expect(wrapper.vm.orderedDateByPositionId.get(100)).toBe('2026-12-01')
  })
})
