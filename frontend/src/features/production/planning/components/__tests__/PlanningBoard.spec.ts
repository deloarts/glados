import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { defineComponent, h } from 'vue'
import type { VueWrapper as Wrapper } from '@vue/test-utils'
import Tooltip from 'openvue/tooltip'

import { mountWithApp } from '@/test-utils/mountWithApp'

import PlanningBoard from '../PlanningBoard.vue'

import type { BoardLane } from '../../utils/planningBoardLanes'
import type { BoardMove } from '../../composables/useBoardPlacement'
import type { ScheduleBoardOrderResponse } from '../../../types/scheduleBoardResponse'

const DAYS = ['2026-08-24', '2026-08-25', '2026-08-26']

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
    planned_start: `${DAYS[0]}T08:00:00Z`,
    planned_end: `${DAYS[0]}T09:00:00Z`,
    lot_position_sequence: 1,
    lot_position_count: 1,
    conflicts: [],
    machine_pool_id: null,
    is_floating: false,
    trial_machine_id: null,
    ...overrides,
  }
}

function makeLane(key: string, overrides: Partial<BoardLane> = {}): BoardLane {
  return {
    key,
    kind: 'machine',
    name: key,
    machineId: 1,
    poolId: null,
    memberNames: [],
    orders: [],
    rows: 1,
    blocks: [],
    ...overrides,
  }
}

function lanesWith(order: ScheduleBoardOrderResponse): BoardLane[] {
  return [
    makeLane('machine-1', {
      orders: [order],
      blocks: [{ key: 'order-10', first: 0, last: 0, row: 0, overdueSince: null, item: { kind: 'order', order } }],
    }),
    makeLane('machine-2', { machineId: 2 }),
    makeLane('crews', { kind: 'crews', machineId: null, orders: null }),
  ]
}

// The order link renders as a plain anchor that keeps its listeners.
const RouterLinkStub = defineComponent({
  setup(_, { slots }) {
    return () => h('a', { href: '#' }, slots.default?.())
  },
})

const mounted: Wrapper[] = []

function mountBoard(order = makeOrder(), props: Record<string, unknown> = {}) {
  const wrapper = mountWithApp(PlanningBoard, {
    attachTo: document.body,
    props: {
      lanes: lanesWith(order),
      days: DAYS,
      committedThrough: null,
      machineNamesById: {},
      canMove: true,
      ...props,
    },
    global: { directives: { tooltip: Tooltip }, stubs: { RouterLink: RouterLinkStub, MadeItemThumbnailCell: true } },
  })
  mounted.push(wrapper)
  return wrapper
}

// jsdom lays nothing out, so the cell under the pointer is named here.
function pointAt(wrapper: Wrapper, laneKey: string, day: string): void {
  const cell = wrapper.find(`[data-lane="${laneKey}"][data-day="${day}"]`).element
  document.elementsFromPoint = vi.fn<(x: number, y: number) => Element[]>(() => [cell])
}

function pointer(target: EventTarget, type: string, x: number, y = 0): void {
  target.dispatchEvent(new MouseEvent(type, { button: 0, clientX: x, clientY: y, bubbles: true }))
}

async function dragTo(wrapper: Wrapper, laneKey: string, day: string): Promise<void> {
  const block = wrapper.get('[data-testid="planning-block"]').element
  pointer(block, 'pointerdown', 0)
  pointAt(wrapper, laneKey, day)
  pointer(window, 'pointermove', 40)
  await wrapper.vm.$nextTick()
  pointer(window, 'pointerup', 40)
}

describe('PlanningBoard', () => {
  beforeEach(() => {
    document.elementsFromPoint = vi.fn<(x: number, y: number) => Element[]>(() => [])
  })

  afterEach(() => {
    for (const wrapper of mounted) wrapper.unmount()
    mounted.length = 0
    document.body.innerHTML = ''
  })

  it('colours a block by what the server says about its committed day', () => {
    const block = (order: ScheduleBoardOrderResponse) =>
      mountBoard(order).get('[data-testid="planning-block"]')

    // A started order may lie past its day, the server no longer calls it late.
    const started = makeOrder({ status: 'in_progress', committed_day: '2026-08-20' })
    expect(block(started).classes()).not.toContain('block--late')
    const late = makeOrder({ committed_day: '2026-08-20', committed_day_late: true })
    expect(block(late).classes()).toContain('block--late')
  })

  it('marks the block of an order whose delivery is late', () => {
    const mark = '[data-testid="planning-block-delivery-late"]'

    expect(mountBoard().find(mark).exists()).toBe(false)
    expect(mountBoard(makeOrder({ delivery_late: true })).find(mark).exists()).toBe(true)
  })

  it('hands up a queued order dropped on another lane and day', async () => {
    const order = makeOrder()
    const wrapper = mountBoard(order)

    await dragTo(wrapper, 'machine-2', DAYS[2]!)

    const moves = wrapper.emitted('move') as [BoardMove][]
    expect(moves).toHaveLength(1)
    expect(moves[0]![0].order).toEqual(order)
    expect(moves[0]![0].from.key).toBe('machine-1')
    expect(moves[0]![0].to.key).toBe('machine-2')
    expect(moves[0]![0].day).toBe(DAYS[2])
  })

  it('moves a copy of the block with the pointer while dragging, and removes it on the drop', async () => {
    const wrapper = mountBoard()
    const block = wrapper.get('[data-testid="planning-block"]').element

    pointer(block, 'pointerdown', 0)
    pointer(window, 'pointermove', 40, 10)
    const ghost = document.body.querySelector<HTMLElement>('.block-ghost')

    expect(ghost).not.toBeNull()
    expect(ghost!.style.transform).toBe('translate(40px, 10px)')
    pointer(window, 'pointerup', 40, 10)
    expect(document.body.querySelector('.block-ghost')).toBeNull()
  })

  it('shows the project, the part and the total time with the machine', () => {
    const wrapper = mountBoard(makeOrder({ estimated_duration_minutes: 90 }))

    const lines = wrapper.findAll('.block-lines > *').map((line) => line.text())
    expect(lines).toEqual(['P-1', 'PN-1', '1.5 h · machine-1'])
  })

  it('lights up the cell under the pointer while dragging', async () => {
    const wrapper = mountBoard()
    const block = wrapper.get('[data-testid="planning-block"]').element

    pointer(block, 'pointerdown', 0)
    pointAt(wrapper, 'machine-2', DAYS[1]!)
    pointer(window, 'pointermove', 40)
    await wrapper.vm.$nextTick()

    expect(wrapper.get(`[data-lane="machine-2"][data-day="${DAYS[1]}"]`).classes()).toContain('day-cell--target')
    expect(wrapper.get('[data-testid="planning-board"]').classes()).toContain('planning-board--dragging')
  })

  it('swallows the click that ends a drag, so the order does not open', async () => {
    const wrapper = mountBoard()
    await dragTo(wrapper, 'machine-2', DAYS[1]!)

    const click = new MouseEvent('click', { bubbles: true, cancelable: true })
    wrapper.get('[data-testid="planning-block"]').element.dispatchEvent(click)

    expect(click.defaultPrevented).toBe(true)
  })

  it('opens the order on the next click after a drag released away from its block', async () => {
    const wrapper = mountBoard()
    await dragTo(wrapper, 'machine-2', DAYS[1]!)
    const block = wrapper.get('[data-testid="planning-block"]').element

    pointer(block, 'pointerdown', 0)
    pointer(window, 'pointerup', 0)
    const click = new MouseEvent('click', { bubbles: true, cancelable: true })
    block.dispatchEvent(click)

    expect(click.defaultPrevented).toBe(false)
  })

  it('keeps a short press a click that opens the order', async () => {
    const wrapper = mountBoard()
    const block = wrapper.get('[data-testid="planning-block"]').element

    pointer(block, 'pointerdown', 0)
    pointAt(wrapper, 'machine-2', DAYS[1]!)
    pointer(window, 'pointermove', 2)
    pointer(window, 'pointerup', 2)
    const click = new MouseEvent('click', { bubbles: true, cancelable: true })
    block.dispatchEvent(click)

    expect(wrapper.emitted('move')).toBeUndefined()
    expect(click.defaultPrevented).toBe(false)
  })

  it('drops nothing on a lane that takes no orders', async () => {
    const wrapper = mountBoard()

    await dragTo(wrapper, 'crews', DAYS[1]!)

    expect(wrapper.emitted('move')).toBeUndefined()
  })

  it('cancels a drag on Escape', async () => {
    const wrapper = mountBoard()
    const block = wrapper.get('[data-testid="planning-block"]').element

    pointer(block, 'pointerdown', 0)
    pointAt(wrapper, 'machine-2', DAYS[1]!)
    pointer(window, 'pointermove', 40)
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    pointer(window, 'pointerup', 40)

    expect(wrapper.emitted('move')).toBeUndefined()
  })

  it.each([
    ['without the rights to move', makeOrder(), { canMove: false }],
    ['an order in progress', makeOrder({ status: 'in_progress' }), {}],
    ['an order whose move is being saved', makeOrder(), { pendingOrderId: 10 }],
  ])('does not drag %s', async (_name, order, props) => {
    const wrapper = mountBoard(order, props)

    await dragTo(wrapper, 'machine-2', DAYS[1]!)

    expect(wrapper.emitted('move')).toBeUndefined()
    expect(wrapper.get('[data-testid="planning-block"]').classes()).not.toContain('block--movable')
  })

  it('marks an order whose lot is not released yet', () => {
    expect(mountBoard(makeOrder({ lot_released: false })).find('[data-testid="planning-block-unreleased"]').exists()).toBe(true)
    expect(mountBoard(makeOrder()).find('[data-testid="planning-block-unreleased"]').exists()).toBe(false)
  })

  it('marks a pinned order', () => {
    expect(mountBoard(makeOrder({ pinned: true })).find('[data-testid="planning-block-pin"]').exists()).toBe(true)
    expect(mountBoard(makeOrder()).find('[data-testid="planning-block-pin"]').exists()).toBe(false)
  })
})
