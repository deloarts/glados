import { describe, it, expect } from 'vitest'

import { makeLotResponse } from '@/test-utils/factories'
import {
  buildPlanningLanes,
  crewOverloads,
  externalSteps,
  isPastCommittedDay,
  laneOf,
  movedOrder,
  placementOf,
  withOrderOn,
} from '../planningBoardLanes'

import type {
  CrewLoadResponse,
  ScheduleBoardMachineResponse,
  ScheduleBoardOrderResponse,
  ScheduleBoardResponse,
} from '../../../types/scheduleBoardResponse'
import type { LotResponse } from '../../../types/productionLotsResponse'

// Monday to Friday and the next Monday; the weekend falls between columns.
const DAYS = ['2026-08-24', '2026-08-25', '2026-08-26', '2026-08-27', '2026-08-28', '2026-08-31']

// Mid-morning UTC is the same day in every tenant timezone the tests run in.
function at(day: string): string {
  return `${day}T10:00:00Z`
}

function makeOrder(overrides: Partial<ScheduleBoardOrderResponse> = {}): ScheduleBoardOrderResponse {
  return {
    order_id: 1,
    production_order_number: 'PO-1',
    lot_id: 1,
    lot_number: 'LOT-1',
    committed_day: null,
    delivery_late: false,
    committed_day_late: false,
    delivery_target_date: null,
    delivery_days_late: null,
    lot_released: true,
    edit_version: 0,
    estimated_duration_minutes: 90,
    project_number: 'P-1',
    made_item_id: 1,
    made_item_part_number: 'PN-1',
    made_item_revision: 'A',
    quantity: 10,
    queue_sequence: 1,
    status: 'queued',
    pinned: false,
    planned_start: at('2026-08-24'),
    planned_end: at('2026-08-24'),
    lot_position_sequence: 1,
    lot_position_count: 1,
    conflicts: [],
    machine_pool_id: null,
    is_floating: false,
    trial_machine_id: null,
    ...overrides,
  }
}

function makeMachine(id: number, orders: ScheduleBoardOrderResponse[] = []): ScheduleBoardMachineResponse {
  return { machine_id: id, machine_internal_name: `Machine ${id}`, orders, capacity: [] }
}

function makeBoard(overrides: Partial<ScheduleBoardResponse> = {}): ScheduleBoardResponse {
  return {
    machines: [],
    pools: [],
    unassigned: [],
    stale_since: null,
    crew_load: null,
    engine_failed: false,
    ...overrides,
  }
}

function build(board: ScheduleBoardResponse) {
  return buildPlanningLanes({ board, days: DAYS, today: DAYS[0]!, external: [], manualName: 'No Assignment' })
}

describe('buildPlanningLanes', () => {
  it('puts each pool above its members, then the other machines, then the manual work', () => {
    const lanes = build(
      makeBoard({
        machines: [makeMachine(1), makeMachine(2), makeMachine(3)],
        pools: [
          { pool_id: 5, pool_name: 'Lathes', machine_ids: [2, 1], orders: [], capacity: [] },
          // Machine 1 already sits below the first pool.
          { pool_id: 6, pool_name: 'All', machine_ids: [1], orders: [], capacity: [] },
        ],
      }),
    )

    expect(lanes.map((l) => [l.key, l.kind])).toEqual([
      ['pool-5', 'pool'],
      ['machine-2', 'member'],
      ['machine-1', 'member'],
      ['pool-6', 'pool'],
      ['machine-3', 'machine'],
      ['manual', 'manual'],
    ])
    expect(lanes[0]!.memberNames).toEqual(['Machine 2', 'Machine 1'])
    expect(lanes.at(-1)!.name).toBe('No Assignment')
  })

  it('draws only the floating orders on a pool lane, while its dialog lists them all', () => {
    const floating = makeOrder({ order_id: 1, machine_pool_id: 5, is_floating: true })
    const onMember = makeOrder({ order_id: 2, machine_pool_id: 5, is_floating: false })
    const [poolLane] = build(
      makeBoard({
        machines: [makeMachine(1, [onMember])],
        pools: [{ pool_id: 5, pool_name: 'Lathes', machine_ids: [1], orders: [floating, onMember], capacity: [] }],
      }),
    )

    expect(poolLane!.blocks.map((b) => b.key)).toEqual(['order-1'])
    expect(poolLane!.orders).toEqual([floating, onMember])
  })

  it('finds the lane an order sits on: its pool while it floats, else its machine', () => {
    const floating = makeOrder({ order_id: 1, machine_pool_id: 5, is_floating: true })
    const onMember = makeOrder({ order_id: 2, machine_pool_id: 5, is_floating: false })
    const lanes = build(
      makeBoard({
        machines: [makeMachine(1, [onMember])],
        pools: [{ pool_id: 5, pool_name: 'Lathes', machine_ids: [1], orders: [floating, onMember], capacity: [] }],
      }),
    )

    expect(laneOf(floating, lanes)?.key).toBe('pool-5')
    expect(laneOf(onMember, lanes)?.key).toBe('machine-1')
  })

  it('places on a pool without a day, and on a machine or the manual lane on the day', () => {
    const lanes = build(
      makeBoard({
        machines: [makeMachine(1, [])],
        pools: [{ pool_id: 5, pool_name: 'Lathes', machine_ids: [1], orders: [], capacity: [] }],
      }),
    )
    const lane = (key: string) => lanes.find((candidate) => candidate.key === key)!

    expect(placementOf(lane('pool-5'), DAYS[1]!)).toEqual({ machine_id: null, machine_pool_id: 5, day: null })
    expect(placementOf(lane('machine-1'), DAYS[1]!)).toEqual({ machine_id: 1, machine_pool_id: null, day: DAYS[1] })
    expect(placementOf(lane('manual'), DAYS[1]!)).toEqual({ machine_id: null, machine_pool_id: null, day: DAYS[1] })
  })

  it('shows a move at once: pinned and committed on a machine with its window shifted, floating on a pool', () => {
    const floating = makeOrder({ machine_pool_id: 5, is_floating: true, trial_machine_id: 1, planned_end: at('2026-08-25') })
    const board = makeBoard({
      machines: [makeMachine(1, []), makeMachine(2, [])],
      pools: [{ pool_id: 5, pool_name: 'Lathes', machine_ids: [1, 2], orders: [floating], capacity: [] }],
    })
    const lanes = build(board)
    const lane = (key: string) => lanes.find((candidate) => candidate.key === key)!

    const onMachine = movedOrder(floating, lane('machine-2'), '2026-08-27')
    expect(onMachine).toMatchObject({
      pinned: true,
      committed_day: '2026-08-27',
      is_floating: false,
      machine_pool_id: 5,
      trial_machine_id: null,
      planned_start: '2026-08-27T10:00:00.000Z',
      planned_end: '2026-08-28T10:00:00.000Z',
    })
    const moved = withOrderOn(board, onMachine, lane('machine-2'))
    expect(moved.machines.map((machine) => machine.orders.length)).toEqual([0, 1])
    // Its pool still lists it, as a pool lists its members' orders.
    expect(moved.pools[0]!.orders).toEqual([onMachine])

    const back = movedOrder(onMachine, lane('pool-5'), '2026-08-27')
    expect(back).toMatchObject({ pinned: false, is_floating: true, machine_pool_id: 5, planned_start: onMachine.planned_start })
    expect(withOrderOn(moved, back, lane('pool-5')).machines.map((machine) => machine.orders.length)).toEqual([0, 0])
    expect(movedOrder(onMachine, lane('manual'), '2026-08-27').machine_pool_id).toBeNull()
  })

  it('stacks orders that share a day and moves a weekend span to the next column', () => {
    const lanes = build(
      makeBoard({
        machines: [
          makeMachine(1, [
            makeOrder({ order_id: 1, planned_start: at('2026-08-24'), planned_end: at('2026-08-25') }),
            makeOrder({ order_id: 2, planned_start: at('2026-08-25'), planned_end: at('2026-08-25') }),
            makeOrder({ order_id: 3, planned_start: at('2026-08-26'), planned_end: at('2026-08-26') }),
            makeOrder({ order_id: 4, planned_start: at('2026-08-29'), planned_end: at('2026-08-29') }),
            // Outside the board and without a date: neither is drawn.
            makeOrder({ order_id: 5, planned_start: at('2026-09-10'), planned_end: at('2026-09-11') }),
            makeOrder({ order_id: 6, planned_start: null, planned_end: null }),
          ]),
        ],
      }),
    )

    const blocks = Object.fromEntries(lanes[0]!.blocks.map((b) => [b.key, [b.first, b.last, b.row]]))
    expect(blocks).toEqual({
      'order-1': [0, 1, 0],
      'order-2': [1, 1, 1],
      'order-3': [2, 2, 0],
      'order-4': [5, 5, 0],
    })
    expect(lanes[0]!.rows).toBe(2)
  })

  it('pins open work that ended before the board to the first column as overdue, and drops a past crew week', () => {
    const crewLoad = {
      weeks: ['2026-08-17'],
      crews: [
        {
          crew_id: 7,
          crew_name: 'Assembly',
          rows: [{ shift_id: 1, shift_name: 'Early', weeks: [{ week_start: '2026-08-17', demand_minutes: 600, available_minutes: 300 }] }],
        },
      ],
    } as unknown as CrewLoadResponse
    const lanes = buildPlanningLanes({
      board: makeBoard({
        crew_load: crewLoad,
        machines: [
          makeMachine(1, [
            makeOrder({ order_id: 1, planned_start: at('2026-08-19'), planned_end: at('2026-08-20') }),
            // Ends on today, a weekend before the first column: pinned, not overdue.
            makeOrder({ order_id: 2, planned_start: at('2026-08-22'), planned_end: at('2026-08-22') }),
          ]),
        ],
      }),
      days: DAYS,
      today: '2026-08-22',
      external: [{ positionId: 9, lotNumber: 'LOT-9', supplierName: 'Hardening Co', firstDay: '2026-08-18', lastDay: '2026-08-21' }],
      manualName: 'No Assignment',
    })

    expect(lanes.map((l) => l.key)).toEqual(['machine-1', 'manual', 'crews', 'external'])
    expect(lanes[0]!.blocks.map((b) => [b.key, b.first, b.last, b.row, b.overdueSince])).toEqual([
      ['order-1', 0, 0, 0, '2026-08-20'],
      ['order-2', 0, 0, 1, null],
    ])
    expect(lanes[2]!.blocks).toEqual([])
    expect(lanes[3]!.blocks.map((b) => [b.first, b.overdueSince])).toEqual([[0, '2026-08-21']])
  })

  it('adds the crews lane only when a crew is over its hours, and the external lane only with steps', () => {
    expect(build(makeBoard()).map((l) => l.key)).toEqual(['manual'])

    const crewLoad: CrewLoadResponse = {
      weeks: ['2026-08-24'],
      crews: [
        {
          crew_id: 7,
          crew_name: 'Assembly',
          four_weeks_available_minutes: 0,
          four_weeks_demand_minutes: 0,
          rows: [
            { shift_id: 1, shift_name: 'Early', weeks: [{ week_start: '2026-08-24', demand_minutes: 600, available_minutes: 300 }] },
          ],
        },
      ],
      shop: [],
      uncovered: [],
      people_without_shift: [],
      shop_four_weeks_available_minutes: 0,
      shop_four_weeks_demand_minutes: 0,
    }
    const lanes = buildPlanningLanes({
      board: makeBoard({ crew_load: crewLoad }),
      days: DAYS,
      today: DAYS[0]!,
      external: [{ positionId: 9, lotNumber: 'LOT-9', supplierName: 'Hardening Co', firstDay: '2026-08-25', lastDay: '2026-08-27' }],
      manualName: 'No Assignment',
    })

    expect(lanes.map((l) => l.key)).toEqual(['manual', 'crews', 'external'])
    // The crew week runs Monday to Sunday, so it ends on the last weekday column.
    expect(lanes[1]!.blocks.map((b) => [b.first, b.last])).toEqual([[0, 4]])
    expect(lanes[2]!.blocks.map((b) => [b.first, b.last])).toEqual([[1, 3]])
  })
})

describe('crewOverloads', () => {
  it('sums the shift rows per week and keeps only the weeks over the hours', () => {
    const crewLoad = {
      weeks: ['2026-08-24', '2026-08-31'],
      crews: [
        {
          crew_id: 7,
          crew_name: 'Assembly',
          rows: [
            {
              shift_id: 1,
              shift_name: 'Early',
              weeks: [
                { week_start: '2026-08-24', demand_minutes: 300, available_minutes: 240 },
                { week_start: '2026-08-31', demand_minutes: 100, available_minutes: 240 },
              ],
            },
            {
              shift_id: 2,
              shift_name: 'Late',
              weeks: [{ week_start: '2026-08-24', demand_minutes: 200, available_minutes: 240 }],
            },
          ],
        },
      ],
    } as unknown as CrewLoadResponse

    expect(crewOverloads(crewLoad)).toEqual([
      { crewId: 7, crewName: 'Assembly', weekStart: '2026-08-24', overMinutes: 20 },
    ])
    expect(crewOverloads(null)).toEqual([])
  })
})

describe('externalSteps', () => {
  function position(overrides: Record<string, unknown>) {
    return {
      id: 1,
      kind: 'external',
      status: 'ordered',
      supplier_name: 'Hardening Co',
      expected_delivery_date: '2026-08-27',
      ...overrides,
    } as unknown as LotResponse['positions'][number]
  }

  it('runs an open external step from its ordered day to its delivery, skipping the rest', () => {
    const lot = makeLotResponse({
      lot_number: 'LOT-9',
      positions: [
        position({ id: 1 }),
        position({ id: 2, status: 'completed' }),
        position({ id: 3, expected_delivery_date: null }),
        position({ id: 4, kind: 'internal' }),
        // Ordered after the expected delivery: the block covers the delivery day.
        position({ id: 5 }),
      ],
    })
    const ordered = new Map<number, string | null>([
      [1, at('2026-08-24')],
      [5, at('2026-08-28')],
    ])

    expect(externalSteps([lot], ordered)).toEqual([
      { positionId: 1, lotNumber: 'LOT-9', supplierName: 'Hardening Co', firstDay: '2026-08-24', lastDay: '2026-08-27' },
      { positionId: 5, lotNumber: 'LOT-9', supplierName: 'Hardening Co', firstDay: '2026-08-27', lastDay: '2026-08-27' },
    ])
  })
})

describe('isPastCommittedDay', () => {
  it('is true only when the forecast start falls after the committed day', () => {
    expect(isPastCommittedDay({ committed_day: '2026-08-24', planned_start: at('2026-08-25') })).toBe(true)
    expect(isPastCommittedDay({ committed_day: '2026-08-24', planned_start: at('2026-08-24') })).toBe(false)
    expect(isPastCommittedDay({ committed_day: '2026-08-25', planned_start: at('2026-08-24') })).toBe(false)
    expect(isPastCommittedDay({ committed_day: null, planned_start: at('2026-08-25') })).toBe(false)
    expect(isPastCommittedDay({ committed_day: '2026-08-24', planned_start: null })).toBe(false)
  })
})
