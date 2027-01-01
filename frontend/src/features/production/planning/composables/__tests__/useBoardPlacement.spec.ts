import { describe, it, expect, vi, beforeEach } from 'vitest'
import { defineComponent, h } from 'vue'
import { flushPromises } from '@vue/test-utils'

import { mountWithApp } from '@/test-utils/mountWithApp'
import { addDays, toDateKey, todayStart } from '@/core/utils/dates'

import type { AppToastOptions } from '@/core/composables/useAppToast'
import type { BoardLane } from '../../utils/planningBoardLanes'
import type { ScheduleBoardOrderResponse, ScheduleBoardResponse } from '../../../types/scheduleBoardResponse'

const placeMock = vi.fn<(id: number, payload: unknown) => Promise<{ edit_version: number; lot_released?: boolean }>>()
const updateMock = vi.fn<(id: number, payload: unknown) => Promise<{ edit_version: number }>>()
const uncommitMock = vi.fn<(id: number) => Promise<unknown>>()
vi.mock('../../../api/placeProductionOrder', () => ({
  placeProductionOrder: (id: number, payload: unknown) => placeMock(id, payload),
}))
vi.mock('../../../api/updateProductionOrder', () => ({
  updateProductionOrder: (id: number, payload: unknown) => updateMock(id, payload),
}))
vi.mock('../../../api/uncommitProductionOrder', () => ({
  uncommitProductionOrder: (id: number) => uncommitMock(id),
}))

const successMock = vi.fn<(summary: string, detail?: string, options?: AppToastOptions) => void>()
const errorMock = vi.fn<(summary: string, detail?: string) => void>()
vi.mock('@/core/composables/useAppToast', () => ({
  useAppToast: () => ({ success: successMock, error: errorMock }),
}))

import { isNoMove, useBoardPlacement } from '../useBoardPlacement'

const TOMORROW = toDateKey(addDays(todayStart(), 1))
const LATER = toDateKey(addDays(todayStart(), 3))

function makeOrder(overrides: Partial<ScheduleBoardOrderResponse> = {}): ScheduleBoardOrderResponse {
  return {
    order_id: 10,
    production_order_number: 'PO-10',
    lot_id: 1,
    lot_number: 'LOT-10',
    committed_day: null,
    delivery_late: false,
    committed_day_late: false,
    delivery_target_date: null,
    delivery_days_late: null,
    lot_released: true,
    edit_version: 3,
    estimated_duration_minutes: 90,
    project_number: 'P-1',
    made_item_id: 1,
    made_item_part_number: 'PN-1',
    made_item_revision: 'A',
    quantity: 5,
    queue_sequence: 1,
    status: 'queued',
    pinned: false,
    planned_start: `${TOMORROW}T08:00:00Z`,
    planned_end: `${TOMORROW}T09:00:00Z`,
    lot_position_sequence: 1,
    lot_position_count: 1,
    conflicts: [],
    machine_pool_id: null,
    is_floating: false,
    trial_machine_id: null,
    ...overrides,
  }
}

function lane(key: string, overrides: Partial<BoardLane> = {}): BoardLane {
  return { key, kind: 'machine', name: key, machineId: 1, poolId: null, memberNames: [], orders: [], rows: 1, blocks: [], ...overrides }
}

const MACHINE_1 = lane('machine-1')
const MACHINE_2 = lane('machine-2', { machineId: 2, name: 'Mill 2' })
const POOL = lane('pool-7', { kind: 'pool', machineId: null, poolId: 7, name: 'Mills' })

// Machines 1 and 2 in pool 7, the order on machine 1.
function makeBoard(order: ScheduleBoardOrderResponse): ScheduleBoardResponse {
  return {
    machines: [
      { machine_id: 1, orders: [order] },
      { machine_id: 2, orders: [] },
    ],
    pools: [{ pool_id: 7, machine_ids: [1, 2], orders: [] }],
    unassigned: [],
  } as unknown as ScheduleBoardResponse
}

function mountComposable(order = makeOrder()) {
  const reload = vi.fn<() => Promise<void>>().mockResolvedValue(undefined)
  const shown = {
    board: makeBoard(order) as ScheduleBoardResponse | null,
    load: reload,
    show: (board: ScheduleBoardResponse) => (shown.board = board),
  }
  let result!: ReturnType<typeof useBoardPlacement>
  mountWithApp(
    defineComponent({
      setup() {
        result = useBoardPlacement(shown)
        return () => h('div')
      },
    }),
  )
  return { result, reload, shown }
}

function ordersOn(shown: { board: ScheduleBoardResponse | null }, machineId: number): ScheduleBoardOrderResponse[] {
  return shown.board!.machines.find((machine) => machine.machine_id === machineId)!.orders
}

// Presses the Undo of the last success toast.
async function pressUndo(): Promise<void> {
  successMock.mock.calls.at(-1)![2]!.action!.run()
  await flushPromises()
}

describe('useBoardPlacement', () => {
  beforeEach(() => {
    placeMock.mockReset().mockResolvedValue({ edit_version: 4 })
    updateMock.mockReset().mockResolvedValue({ edit_version: 6 })
    uncommitMock.mockReset().mockResolvedValue({})
    successMock.mockReset()
    errorMock.mockReset()
  })

  it('places an order on a machine for the day, reloads and offers Undo', async () => {
    const { result, reload } = mountComposable()

    await result.move({ order: makeOrder(), from: MACHINE_1, to: MACHINE_2, day: LATER })

    expect(placeMock).toHaveBeenCalledWith(10, { machine_id: 2, machine_pool_id: null, day: LATER, expected_edit_version: 3 })
    expect(reload).toHaveBeenCalledOnce()
    const [summary, detail, options] = successMock.mock.calls[0]!
    expect(summary).toBe('PO-10')
    expect(detail).toContain('Mill 2')
    expect(options?.action?.label).toBe('Undo')
    expect(result.pendingOrderId.value).toBeNull()
  })

  it('says in the toast that a drop on a day released the lot', async () => {
    const { result } = mountComposable()
    placeMock.mockResolvedValueOnce({ edit_version: 4, lot_released: true })

    await result.move({ order: makeOrder({ lot_released: false }), from: MACHINE_1, to: MACHINE_2, day: LATER })

    const [, detail] = successMock.mock.calls[0]!
    expect(detail).toContain('Lot LOT-10 is released to the floor.')
  })

  it('gives an order back to a pool without a day', async () => {
    const { result } = mountComposable()

    await result.move({ order: makeOrder(), from: MACHINE_1, to: POOL, day: LATER })

    expect(placeMock).toHaveBeenCalledWith(10, { machine_id: null, machine_pool_id: 7, day: null, expected_edit_version: 3 })
  })

  it('shows the move on the board at once, pending until the server answers', async () => {
    let answer!: (saved: { edit_version: number }) => void
    placeMock.mockReturnValue(new Promise((resolve) => (answer = resolve)))
    const { result, shown } = mountComposable()

    const moving = result.move({ order: makeOrder(), from: MACHINE_1, to: MACHINE_2, day: LATER })

    expect(ordersOn(shown, 1)).toEqual([])
    expect(ordersOn(shown, 2)).toEqual([expect.objectContaining({ order_id: 10, pinned: true, committed_day: LATER })])
    expect(result.pendingOrderId.value).toBe(10)
    answer({ edit_version: 4 })
    await moving
    expect(result.pendingOrderId.value).toBeNull()
  })

  it('shows a refusal as an error toast, puts the order back and reads the board again', async () => {
    placeMock.mockRejectedValue(new Error('no working time left'))
    const order = makeOrder()
    const { result, reload, shown } = mountComposable(order)

    await result.move({ order, from: MACHINE_1, to: MACHINE_2, day: LATER })

    expect(errorMock).toHaveBeenCalledOnce()
    expect(ordersOn(shown, 1)).toEqual([order])
    expect(ordersOn(shown, 2)).toEqual([])
    expect(reload).toHaveBeenCalledOnce()
    expect(successMock).not.toHaveBeenCalled()
  })

  it('lets place reject, for a dialog that shows the refusal itself', async () => {
    placeMock.mockRejectedValue(new Error('refused'))
    const { result } = mountComposable()

    await expect(result.place({ order: makeOrder(), from: MACHINE_1, to: MACHINE_2, day: LATER })).rejects.toThrow('refused')
    expect(errorMock).not.toHaveBeenCalled()
  })

  it('saves nothing for a drop where the order already is', async () => {
    const { result } = mountComposable()

    await result.move({ order: makeOrder(), from: MACHINE_1, to: MACHINE_1, day: TOMORROW })

    expect(placeMock).not.toHaveBeenCalled()
  })

  it('undoes a move of an unpinned, provisional order: back on its day, unpinned, provisional', async () => {
    const order = makeOrder()
    const { result, reload, shown } = mountComposable(order)
    await result.move({ order, from: MACHINE_1, to: MACHINE_2, day: LATER })
    placeMock.mockResolvedValue({ edit_version: 5 })

    await pressUndo()

    expect(ordersOn(shown, 1)).toEqual([order])

    expect(placeMock).toHaveBeenLastCalledWith(10, { machine_id: 1, day: TOMORROW, queue_sequence: 1, expected_edit_version: 4 })
    expect(updateMock).toHaveBeenCalledWith(10, { pinned: false, expected_edit_version: 5 })
    expect(uncommitMock).toHaveBeenCalledWith(10)
    expect(reload).toHaveBeenCalledTimes(2)
    expect(successMock).toHaveBeenLastCalledWith('PO-10', 'Moved back.')
  })

  it('undoes a move of a pinned, committed order without unpinning or uncommitting it', async () => {
    const { result } = mountComposable()
    await result.move({
      order: makeOrder({ pinned: true, committed_day: TOMORROW }),
      from: MACHINE_1,
      to: MACHINE_2,
      day: LATER,
    })

    await pressUndo()

    expect(placeMock).toHaveBeenLastCalledWith(10, { machine_id: 1, day: TOMORROW, queue_sequence: 1, expected_edit_version: 4 })
    expect(updateMock).not.toHaveBeenCalled()
    expect(uncommitMock).not.toHaveBeenCalled()
  })

  it('undoes a move of a committed floating order: committed for its day on its likely member, then back to its place in the pool', async () => {
    const { result } = mountComposable()
    const floating = makeOrder({
      is_floating: true,
      machine_pool_id: 7,
      trial_machine_id: 2,
      committed_day: TOMORROW,
      queue_sequence: 4,
    })
    await result.move({ order: floating, from: POOL, to: MACHINE_1, day: LATER })
    placeMock.mockResolvedValueOnce({ edit_version: 5 }).mockResolvedValueOnce({ edit_version: 6 })

    await pressUndo()

    expect(placeMock.mock.calls.slice(1)).toEqual([
      [10, { machine_id: 2, day: TOMORROW, expected_edit_version: 4 }],
      [10, { machine_pool_id: 7, queue_sequence: 4, expected_edit_version: 5 }],
    ])
    expect(uncommitMock).not.toHaveBeenCalled()
  })

  it('moves a start day that has passed to today on Undo', async () => {
    const { result } = mountComposable()
    const overdue = makeOrder({ planned_start: '2020-01-06T08:00:00Z', pinned: true, committed_day: '2020-01-06' })
    await result.move({ order: overdue, from: MACHINE_1, to: MACHINE_2, day: LATER })

    await pressUndo()

    expect(placeMock).toHaveBeenLastCalledWith(10, {
      machine_id: 1,
      day: toDateKey(todayStart()),
      queue_sequence: 1,
      expected_edit_version: 4,
    })
  })

  it('reads the board again after an Undo the server refuses halfway', async () => {
    const { result, reload } = mountComposable()
    await result.move({ order: makeOrder(), from: MACHINE_1, to: MACHINE_2, day: LATER })
    updateMock.mockRejectedValue(new Error('changed meanwhile'))

    await pressUndo()

    expect(errorMock).toHaveBeenCalledOnce()
    expect(reload).toHaveBeenCalledTimes(2)
  })
})

describe('isNoMove', () => {
  it('is a drop on the same lane and the start day, or on the same pool', () => {
    expect(isNoMove({ order: makeOrder(), from: MACHINE_1, to: MACHINE_1, day: TOMORROW })).toBe(true)
    expect(isNoMove({ order: makeOrder(), from: MACHINE_1, to: MACHINE_1, day: LATER })).toBe(false)
    expect(isNoMove({ order: makeOrder(), from: POOL, to: POOL, day: LATER })).toBe(true)
    expect(isNoMove({ order: makeOrder(), from: MACHINE_1, to: MACHINE_2, day: TOMORROW })).toBe(false)
  })
})
