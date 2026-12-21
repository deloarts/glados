import { DAY_MS, toLocalDayStart, todayStart } from '@/core/utils/dates'
import { runningSince } from './runningSince'
import type { ProductionOrderResponse } from '../types/productionOrdersResponse'
import type { LotPositionResponse, LotResponse } from '../types/productionLotsResponse'
import { sortedBySequence } from './sequence'

// Only for the client-side estimate of an order the backend has not
// scheduled yet. Durations round up to whole days of this many minutes.
const ONE_DAY_MINUTES = 8 * 60

const ACTIVE_STATUSES = new Set<ProductionOrderResponse['status']>([
  'queued',
  'in_progress',
  'paused',
])

export function isActiveProductionOrder(order: ProductionOrderResponse): boolean {
  return ACTIVE_STATUSES.has(order.status)
}

function orderTaskId(order: ProductionOrderResponse): string {
  return `order-${order.id}`
}

function externalTaskId(position: LotPositionResponse): string {
  return `external-${position.id}`
}

function durationDaysFor(order: ProductionOrderResponse): number {
  const minutes =
    order.estimated_duration_minutes > 0 ? order.estimated_duration_minutes : ONE_DAY_MINUTES
  return Math.max(1, Math.ceil(minutes / ONE_DAY_MINUTES))
}

export interface ProjectedSpan {
  start: Date
  end: Date
}

interface OrderPlanningNode {
  kind: 'order'
  id: string
  order: ProductionOrderResponse
}

interface ExternalPlanningNode {
  kind: 'external'
  id: string
  position: LotPositionResponse
}

type PlanningNode = OrderPlanningNode | ExternalPlanningNode

export interface ProductionScheduleParams {
  machines: { id: number; internal_name: string }[]
  // Only queued, in-progress and paused orders carry a forward schedule.
  orders: ProductionOrderResponse[]
  // Lots referenced by an active order; only positions are read.
  lots: LotResponse[]
  // External position id to its order item's ordered_date. Without one the
  // step renders as a point at its delivery date.
  orderedDateByPositionId: Map<number, string | null>
  now?: Date
}

// The dependency graph and schedule the queue board buckets its orders by.
// A queued order follows the previous order on its machine and its lot
// predecessor. External steps are nodes with fixed dates, positions without
// an order are skipped, and pinned and running orders are anchors.
function buildScheduleGraph(params: ProductionScheduleParams) {
  const { machines, orders, lots, orderedDateByPositionId } = params
  const now = todayStart(params.now)

  const activeOrders = orders.filter(isActiveProductionOrder)

  const nodesById = new Map<string, PlanningNode>()
  const machinePredecessor = new Map<string, string>()
  const lotPredecessors = new Map<string, string[]>()

  for (const order of activeOrders) {
    const id = orderTaskId(order)
    nodesById.set(id, { kind: 'order', id, order })
  }

  const ordersByPosition = new Map<number, ProductionOrderResponse[]>()
  for (const order of activeOrders) {
    const list = ordersByPosition.get(order.lot_position_id)
    if (list) list.push(order)
    else ordersByPosition.set(order.lot_position_id, [order])
  }

  for (const lot of lots) {
    const sortedPositions = sortedBySequence(lot.positions)

    const nodeGroups: PlanningNode[][] = []
    for (const position of sortedPositions) {
      if (position.kind === 'external') {
        // Shown even without a delivery date so the chain stays connected.
        const id = externalTaskId(position)
        const node: PlanningNode = { kind: 'external', id, position }
        nodesById.set(id, node)
        nodeGroups.push([node])
        continue
      }

      const positionOrders = ordersByPosition.get(position.id) ?? []
      if (positionOrders.length === 0) continue
      nodeGroups.push(
        positionOrders
          .map((order) => nodesById.get(orderTaskId(order)))
          .filter((n): n is PlanningNode => !!n),
      )
    }

    for (let i = 1; i < nodeGroups.length; i++) {
      const predecessors = nodeGroups[i - 1]
      const successors = nodeGroups[i]
      if (!predecessors || !successors) continue

      for (const successor of successors) {
        const list = lotPredecessors.get(successor.id) ?? []
        for (const predecessor of predecessors) {
          list.push(predecessor.id)
        }
        lotPredecessors.set(successor.id, list)
      }
    }
  }

  // Only real machines; the unassigned bucket has no capacity to pack against.
  for (const machine of machines) {
    const machineOrders = activeOrders
      .filter((order) => order.machine_id === machine.id)
      .sort((a, b) => a.queue_sequence - b.queue_sequence)
    for (let i = 1; i < machineOrders.length; i++) {
      const current = machineOrders[i]
      const previous = machineOrders[i - 1]
      if (!current || !previous) continue
      machinePredecessor.set(orderTaskId(current), orderTaskId(previous))
    }
  }

  const spanCache = new Map<string, ProjectedSpan>()
  const resolving = new Set<string>()

  function computeSpan(nodeId: string): ProjectedSpan {
    const cached = spanCache.get(nodeId)
    if (cached) return cached

    const node = nodesById.get(nodeId)
    if (!node || resolving.has(nodeId)) {
      // Missing id or a cycle in malformed data; fall back to now.
      const span = { start: now, end: now }
      spanCache.set(nodeId, span)
      return span
    }
    resolving.add(nodeId)

    const lotPredIds = lotPredecessors.get(nodeId) ?? []
    const lotPredEnd =
      lotPredIds.length > 0
        ? new Date(Math.max(...lotPredIds.map((id) => computeSpan(id).end.getTime())))
        : null

    let span: ProjectedSpan
    if (node.kind === 'external') {
      if (node.position.expected_delivery_date) {
        const end = toLocalDayStart(node.position.expected_delivery_date)
        const orderedDateRaw = orderedDateByPositionId.get(node.position.id)
        // Both endpoints collapse to the start of their local day so the instant
        // and the calendar date stay comparable.
        const orderedDate = orderedDateRaw ? toLocalDayStart(orderedDateRaw) : null
        // Spans from ordering to expected delivery; a later ordered date is clamped.
        const start = orderedDate && orderedDate.getTime() <= end.getTime() ? orderedDate : end
        span = { start, end }
      } else {
        // Without a delivery date it sits at its earliest possible point.
        const start = lotPredEnd && lotPredEnd > now ? lotPredEnd : now
        span = { start, end: start }
      }
    } else {
      const order = node.order
      const durationMs = durationDaysFor(order) * DAY_MS
      // A started order runs from its latest start or resume, like the backend walk.
      const runningStart = order.status === 'queued' ? null : runningSince(order)

      if (runningStart) {
        const start = toLocalDayStart(runningStart.toISOString())
        const estimatedEnd = new Date(start.getTime() + durationMs)
        // The walk stretches the planned end of an order that overruns.
        const plannedEnd = order.planned_end ? toLocalDayStart(order.planned_end) : null
        span = { start, end: plannedEnd && plannedEnd > estimatedEnd ? plannedEnd : estimatedEnd }
      } else if (order.planned_start) {
        // The backend's schedule is authoritative whenever it exists.
        const start = toLocalDayStart(order.planned_start)
        const end = order.planned_end
          ? toLocalDayStart(order.planned_end)
          : new Date(start.getTime() + durationMs)
        span = { start, end: end > start ? end : new Date(start.getTime() + durationMs) }
      } else {
        // A client-side guess until the backend schedules the order.
        const machinePredId = machinePredecessor.get(nodeId)
        const machinePredEnd = machinePredId ? computeSpan(machinePredId).end : null

        const notBefore = order.not_before ? toLocalDayStart(order.not_before) : null

        const candidates = [now, notBefore, machinePredEnd, lotPredEnd].filter(
          (d): d is Date => d !== null,
        )
        const start = new Date(Math.max(...candidates.map((d) => d.getTime())))
        span = { start, end: new Date(start.getTime() + durationMs) }
      }
    }

    resolving.delete(nodeId)
    spanCache.set(nodeId, span)
    return span
  }

  return { nodesById, computeSpan }
}

// The projected schedule alone, used by the kanban to bucket orders.
export function computeProductionSchedule(
  params: ProductionScheduleParams,
): Map<number, ProjectedSpan> {
  const { nodesById, computeSpan } = buildScheduleGraph(params)
  const spanByOrderId = new Map<number, ProjectedSpan>()
  for (const node of nodesById.values()) {
    if (node.kind === 'order') {
      spanByOrderId.set(node.order.id, computeSpan(node.id))
    }
  }
  return spanByOrderId
}
