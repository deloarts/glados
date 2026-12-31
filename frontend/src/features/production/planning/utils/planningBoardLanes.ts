// The lanes of the planning board: one per pool with its member machines
// below it, one per remaining machine, one for the manual work, one for
// crews over their hours and one for external work. Each lane packs its
// blocks into rows, so blocks that share a day sit above one another.
import { addDays, toDateKey, toDayKey } from '@/core/utils/dates'

import type {
  CrewLoadResponse,
  ScheduleBoardOrderResponse,
  ScheduleBoardResponse,
} from '../../types/scheduleBoardResponse'
import type { LotResponse } from '../../types/productionLotsResponse'

export type LaneKind = 'pool' | 'member' | 'machine' | 'manual' | 'crews' | 'external'

// An external step of an open lot, from its ordering to its expected delivery.
export interface ExternalStep {
  positionId: number
  lotNumber: string
  supplierName: string
  firstDay: string
  lastDay: string
}

// A crew whose work in one week needs more people minutes than it has.
export interface CrewOverload {
  crewId: number
  crewName: string
  weekStart: string
  overMinutes: number
}

export type LaneItem =
  | { kind: 'order'; order: ScheduleBoardOrderResponse }
  | { kind: 'external'; step: ExternalStep }
  | { kind: 'crew'; overload: CrewOverload }

export interface LaneBlock {
  key: string
  // The first and last day column the block covers, counted from 0.
  first: number
  last: number
  row: number
  // The day the work should have ended by, set when that day has passed.
  overdueSince: string | null
  item: LaneItem
}

export interface BoardLane {
  key: string
  kind: LaneKind
  name: string
  machineId: number | null
  poolId: number | null
  // The member machines' names of a pool lane.
  memberNames: string[]
  // The orders the lane's dialog lists, null for a lane without one.
  orders: ScheduleBoardOrderResponse[] | null
  rows: number
  blocks: LaneBlock[]
}

interface Span {
  key: string
  firstDay: string
  lastDay: string
  item: LaneItem
}

// The day columns a span covers, or null when it lies outside the board. A
// span that falls between two columns, such as one on a weekend, takes the
// next column. Open work that should have ended by today and before the
// board sits on its first column, so overdue work, and work ending on a
// weekend today, stays in sight. A crew's past week drops.
function columns(span: Span, days: string[], today: string): { first: number; last: number } | null {
  const firstDay = days[0]
  const lastDay = days[days.length - 1]
  if (firstDay === undefined || lastDay === undefined || span.firstDay > lastDay) return null
  if (span.lastDay < firstDay) {
    return span.item.kind !== 'crew' && span.lastDay <= today ? { first: 0, last: 0 } : null
  }
  const first = days.findIndex((day) => day >= span.firstDay)
  let last = days.length - 1
  while (last > first && (days[last] ?? '') > span.lastDay) last--
  return { first, last }
}

// Puts each span into the first row that is free over its columns.
function pack(spans: Span[], days: string[], today: string): { blocks: LaneBlock[]; rows: number } {
  const placed = spans
    .map((span) => ({ span, cols: columns(span, days, today) }))
    .filter((entry): entry is { span: Span; cols: { first: number; last: number } } => entry.cols !== null)
    .sort((a, b) => a.cols.first - b.cols.first || a.cols.last - b.cols.last || a.span.key.localeCompare(b.span.key))
  const rowEnds: number[] = []
  const blocks = placed.map(({ span, cols }) => {
    let row = rowEnds.findIndex((end) => end < cols.first)
    if (row === -1) row = rowEnds.push(cols.last) - 1
    else rowEnds[row] = cols.last
    const overdueSince = span.item.kind !== 'crew' && span.lastDay < today ? span.lastDay : null
    return { key: span.key, first: cols.first, last: cols.last, row, overdueSince, item: span.item }
  })
  return { blocks, rows: Math.max(1, rowEnds.length) }
}

function orderSpans(orders: ScheduleBoardOrderResponse[]): Span[] {
  return orders
    .filter((order) => order.planned_start)
    .map((order) => ({
      key: `order-${order.order_id}`,
      firstDay: toDayKey(order.planned_start as string),
      lastDay: toDayKey(order.planned_end ?? (order.planned_start as string)),
      item: { kind: 'order', order },
    }))
}

function lane(
  base: Omit<BoardLane, 'rows' | 'blocks'>,
  spans: Span[],
  { days, today }: Pick<PlanningLanesParams, 'days' | 'today'>,
): BoardLane {
  return { ...base, ...pack(spans, days, today) }
}

/** Whether orders can be dropped on a lane: a machine, a pool or the manual work. */
export function isDropLane(lane: BoardLane): boolean {
  return lane.orders !== null
}

/**
 * Whether an order can be moved on the board. A started one has its machine
 * and its dates from the floor.
 */
export function isMovable(order: ScheduleBoardOrderResponse): boolean {
  return order.status === 'queued'
}

/**
 * The lane an order sits on: its pool's while it floats, else the lane of its
 * machine or the manual lane. A pool also lists the orders of its members,
 * so its list alone does not tell.
 */
export function laneOf(order: ScheduleBoardOrderResponse, lanes: BoardLane[]): BoardLane | null {
  return (
    lanes.find((lane) =>
      order.is_floating
        ? lane.poolId === order.machine_pool_id
        : lane.poolId === null && !!lane.orders?.some((listed) => listed.order_id === order.order_id),
    ) ?? null
  )
}

/**
 * Where a move places an order: a pool without a day, so the scheduler picks
 * the member and the day again, a machine or the manual lane on the day.
 */
export function placementOf(
  lane: BoardLane,
  day: string,
): { machine_id: number | null; machine_pool_id: number | null; day: string | null } {
  if (lane.poolId !== null) return { machine_id: null, machine_pool_id: lane.poolId, day: null }
  return { machine_id: lane.machineId, machine_pool_id: null, day }
}

const DAY_MS = 24 * 60 * 60 * 1000

/**
 * The order as a move to the lane and the day leaves it, until the board is
 * read again: on a pool it floats unpinned and keeps its dates, elsewhere it
 * is pinned and committed for the day, its window shifted whole to that day.
 * A machine keeps the order's pool, the manual lane clears it.
 */
export function movedOrder(order: ScheduleBoardOrderResponse, lane: BoardLane, day: string): ScheduleBoardOrderResponse {
  if (lane.poolId !== null) {
    return { ...order, pinned: false, is_floating: true, machine_pool_id: lane.poolId, trial_machine_id: null }
  }
  const startDay = order.planned_start ? toDayKey(order.planned_start) : day
  const shift = Math.round((Date.parse(day) - Date.parse(startDay)) / DAY_MS) * DAY_MS
  const shifted = (iso: string | null) => (iso ? new Date(Date.parse(iso) + shift).toISOString() : iso)
  return {
    ...order,
    pinned: true,
    committed_day: day,
    committed_day_late: false,
    is_floating: false,
    trial_machine_id: null,
    machine_pool_id: lane.machineId === null ? null : order.machine_pool_id,
    planned_start: shifted(order.planned_start),
    planned_end: shifted(order.planned_end),
  }
}

/**
 * The board with an order on a lane: it leaves every list it was in and
 * joins the lane's, and its pool's, which also lists the orders of its
 * members.
 */
export function withOrderOn(
  board: ScheduleBoardResponse,
  order: ScheduleBoardOrderResponse,
  lane: BoardLane,
): ScheduleBoardResponse {
  const place = (orders: ScheduleBoardOrderResponse[], here: boolean) => {
    const others = orders.filter((listed) => listed.order_id !== order.order_id)
    return here ? [...others, order] : others
  }
  return {
    ...board,
    machines: board.machines.map((m) => ({ ...m, orders: place(m.orders, m.machine_id === lane.machineId) })),
    pools: board.pools.map((p) => ({ ...p, orders: place(p.orders, p.pool_id === order.machine_pool_id) })),
    unassigned: place(board.unassigned, lane.kind === 'manual'),
  }
}

/** Whether an order is forecast to start after the day the floor was told. */
export function isPastCommittedDay(order: {
  committed_day?: string | null
  planned_start?: string | null
}): boolean {
  if (!order.committed_day || !order.planned_start) return false
  return toDayKey(order.planned_start) > order.committed_day
}

/** The external steps of the lots that are not delivered yet and have a date. */
export function externalSteps(
  lots: LotResponse[],
  orderedDateByPositionId: Map<number, string | null>,
): ExternalStep[] {
  return lots.flatMap((lot) =>
    (lot.positions ?? [])
      .filter((position) => position.kind === 'external' && position.status !== 'completed')
      .filter((position) => position.expected_delivery_date)
      .map((position) => {
        const lastDay = toDayKey(position.expected_delivery_date as string)
        const ordered = orderedDateByPositionId.get(position.id)
        const firstDay = ordered && toDayKey(ordered) <= lastDay ? toDayKey(ordered) : lastDay
        return {
          positionId: position.id,
          lotNumber: lot.lot_number,
          supplierName: position.supplier_name,
          firstDay,
          lastDay,
        }
      }),
  )
}

/** Each crew's weeks whose demand passes the people minutes it has. */
export function crewOverloads(crewLoad: CrewLoadResponse | null | undefined): CrewOverload[] {
  if (!crewLoad) return []
  return crewLoad.crews.flatMap((crew) =>
    crewLoad.weeks.flatMap((weekStart) => {
      let demand = 0
      let available = 0
      for (const row of crew.rows) {
        const week = row.weeks.find((w) => w.week_start === weekStart)
        demand += week?.demand_minutes ?? 0
        available += week?.available_minutes ?? 0
      }
      const overMinutes = demand - available
      if (overMinutes <= 0) return []
      return [{ crewId: crew.crew_id, crewName: crew.crew_name, weekStart, overMinutes }]
    }),
  )
}

export interface PlanningLanesParams {
  board: ScheduleBoardResponse
  // The day columns as YYYY-MM-DD, in order.
  days: string[]
  // Today as YYYY-MM-DD: open work that should have ended before it is overdue.
  today: string
  external: ExternalStep[]
  manualName: string
}

export function buildPlanningLanes(params: PlanningLanesParams): BoardLane[] {
  const { board, external, manualName } = params
  const machinesById = new Map(board.machines.map((machine) => [machine.machine_id, machine]))
  const shown = new Set<number>()
  const machineLane = (machineId: number, kind: LaneKind): BoardLane | null => {
    const machine = machinesById.get(machineId)
    if (!machine || shown.has(machineId)) return null
    shown.add(machineId)
    return lane(
      {
        key: `machine-${machineId}`,
        kind,
        name: machine.machine_internal_name,
        machineId,
        poolId: null,
        memberNames: [],
        orders: machine.orders,
      },
      orderSpans(machine.orders),
      params,
    )
  }

  const lanes: BoardLane[] = []
  for (const pool of board.pools) {
    lanes.push(
      lane(
        {
          key: `pool-${pool.pool_id}`,
          kind: 'pool',
          name: pool.pool_name,
          machineId: null,
          poolId: pool.pool_id,
          memberNames: pool.machine_ids
            .map((id) => machinesById.get(id)?.machine_internal_name)
            .filter((name): name is string => !!name),
          orders: pool.orders,
        },
        // Orders already on a member show on that member's lane.
        orderSpans(pool.orders.filter((order) => order.is_floating)),
        params,
      ),
    )
    // A machine in several pools sits below the first of them.
    for (const id of pool.machine_ids) {
      const member = machineLane(id, 'member')
      if (member) lanes.push(member)
    }
  }
  for (const machine of board.machines) {
    const own = machineLane(machine.machine_id, 'machine')
    if (own) lanes.push(own)
  }
  lanes.push(
    lane(
      { key: 'manual', kind: 'manual', name: manualName, machineId: null, poolId: null, memberNames: [], orders: board.unassigned },
      orderSpans(board.unassigned),
      params,
    ),
  )

  const overloads = crewOverloads(board.crew_load)
  if (overloads.length > 0) {
    lanes.push(
      lane(
        { key: 'crews', kind: 'crews', name: '', machineId: null, poolId: null, memberNames: [], orders: null },
        overloads.map((overload) => ({
          key: `crew-${overload.crewId}-${overload.weekStart}`,
          firstDay: overload.weekStart,
          lastDay: toDateKey(addDays(new Date(`${overload.weekStart}T00:00:00`), 6)),
          item: { kind: 'crew', overload },
        })),
        params,
      ),
    )
  }
  if (external.length > 0) {
    lanes.push(
      lane(
        { key: 'external', kind: 'external', name: '', machineId: null, poolId: null, memberNames: [], orders: null },
        external.map((step) => ({
          key: `external-${step.positionId}`,
          firstDay: step.firstDay,
          lastDay: step.lastDay,
          item: { kind: 'external', step },
        })),
        params,
      ),
    )
  }
  return lanes
}
