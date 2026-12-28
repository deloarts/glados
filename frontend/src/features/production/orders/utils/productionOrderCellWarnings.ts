import { conflictLabelKey, conflictTooltipKey, orderConflicts } from '../../utils/productionOrderConflicts'

import type { ProductionOrderResponse, ScheduleConflict } from '../../types/productionOrdersResponse'

/** The list column a scheduling warning of an order is shown in. */
export type OrderWarningColumn = 'state' | 'process' | 'work' | 'estimated' | 'plannedStart' | 'plannedEnd'

// The board shows every warning as a tag on the card. The list shows each
// one in the cell it is about, so the status column keeps only the status
// and Late.
const CONFLICT_COLUMN: Record<ScheduleConflict, OrderWarningColumn> = {
  no_machine_assigned: 'work',
  capability_mismatch: 'work',
  machine_down: 'work',
  no_working_time: 'work',
  uncategorized_step: 'process',
  position_not_fully_queued: 'state',
  waiting_on_predecessor: 'state',
  waiting_on_material: 'state',
  estimate_from_time_budget: 'estimated',
  missing_time_estimate: 'estimated',
  setup_assessed_for_other_predecessor: 'estimated',
  external_date_before_predecessor: 'plannedStart',
  window_overlap: 'plannedStart',
  window_before_predecessor: 'plannedStart',
  chain_cycle: 'plannedStart',
  crew_overload: 'plannedStart',
  no_crew_hours: 'plannedStart',
  past_target_date: 'plannedEnd',
}

export interface OrderCellWarning {
  key: string
  labelKey: string
  tooltipKey: string
}

/**
 * The warnings of an order that belong in the given column. The lot release
 * is a readiness reason, so it joins the state column, and a running order past its planned end has
 * overrun, which the planned end shows. Manual and inspection work never
 * gets a machine, so a missing machine is no warning there.
 */
export function orderCellWarnings(
  order: ProductionOrderResponse,
  column: OrderWarningColumn,
  machineLess: boolean,
  now: Date = new Date(),
): OrderCellWarning[] {
  const warnings: OrderCellWarning[] = []
  if (
    column === 'plannedEnd' &&
    order.status === 'in_progress' &&
    order.planned_end &&
    new Date(order.planned_end) < now
  ) {
    warnings.push({
      key: 'overrun',
      labelKey: 'productionOrders.tags.overrun',
      tooltipKey: 'productionOrders.tags.overrunTooltip',
    })
  }
  if (column === 'state') {
    if (!order.lot_released) {
      warnings.push({
        key: 'not_released',
        labelKey: 'productionSchedule.release.notReleasedTag',
        tooltipKey: 'productionSchedule.release.notReleasedTooltip',
      })
    }
  }
  for (const conflict of orderConflicts(order)) {
    if (CONFLICT_COLUMN[conflict] !== column) continue
    if (machineLess && conflict === 'no_machine_assigned') continue
    warnings.push({
      key: conflict,
      labelKey: conflictLabelKey(conflict),
      tooltipKey: conflictTooltipKey(conflict),
    })
  }
  return warnings
}
