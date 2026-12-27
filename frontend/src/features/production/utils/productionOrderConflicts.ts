import type { ScheduleConflict } from '../types/productionOrdersResponse'

export const conflictSeverity: Record<ScheduleConflict, string> = {
  no_machine_assigned: 'secondary',
  capability_mismatch: 'danger',
  uncategorized_step: 'warn',
  position_not_fully_queued: 'warn',
  waiting_on_predecessor: 'info',
  // Harder blocker than waiting_on_predecessor: this is a sequence-1 order
  // whose raw material hasn't even arrived yet (no demand, unallocated, or
  // undelivered). Nothing to do but wait on receiving, so it's flagged a
  // level above the plain "info" a mid-chain predecessor wait gets.
  waiting_on_material: 'warn',
  estimate_from_time_budget: 'secondary',
  missing_time_estimate: 'warn',
  past_target_date: 'danger',
  external_date_before_predecessor: 'warn',
  // The order's own machine is unavailable right now, not just a soft
  // scheduling nudge, so it gets the hardest severity level, same as
  // past_target_date.
  machine_down: 'danger',
  // The machine has no working time at all, so the order has no dates.
  no_working_time: 'danger',
  // A pinned or frozen window that the order before it runs into.
  window_overlap: 'warn',
  // A pinned or frozen window that starts before its pieces can be there.
  window_before_predecessor: 'warn',
  // A step queued ahead of its own predecessor: undated until reordered.
  chain_cycle: 'danger',
  // A kept window the crew members on shift cannot staff in full.
  crew_overload: 'warn',
  // Nobody qualified has minutes on shift for months: undated.
  no_crew_hours: 'danger',
  // The expected setup was entered with another order ahead; it still counts.
  setup_assessed_for_other_predecessor: 'info',
}

// The warnings an order shows. The order's own raw material flag and the
// schedule's waiting_on_material conflict say the same thing, that no raw
// material has arrived for the first step yet, so both surface as that one
// conflict and never as two tags.
export function orderConflicts(order: {
  conflicts?: readonly ScheduleConflict[] | null
  waiting_on_raw_material?: boolean | null
}): ScheduleConflict[] {
  const conflicts = [...(order.conflicts ?? [])]
  if (order.waiting_on_raw_material && !conflicts.includes('waiting_on_material')) {
    conflicts.push('waiting_on_material')
  }
  return conflicts
}

export function conflictLabelKey(conflict: ScheduleConflict): string {
  return `productionQueue.conflicts.${conflict}`
}

export function conflictTooltipKey(conflict: ScheduleConflict): string {
  return `productionQueue.conflicts.${conflict}Tooltip`
}

// The orders of a position that still wait for a machine: neither a machine
// nor a pool is chosen. Read off the backend's no_machine_assigned conflict,
// so the lots list, the lot detail and the selection all apply one rule; a
// pool assignment is a planner decision, not a missing machine.
export function ordersWithoutMachine<T extends { conflicts?: readonly string[] | null }>(
  position: { production_orders?: readonly T[] | null } | null | undefined,
): T[] {
  return (position?.production_orders ?? []).filter((o) =>
    (o.conflicts ?? []).includes('no_machine_assigned'),
  )
}
