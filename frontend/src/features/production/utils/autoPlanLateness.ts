import type { AutoPlanOrderDiffResponse, PromiseChangeResponse } from '../types/scheduleBoardResponse'

// The lots whose promise the draft turns red: their forecast finish passes
// the target date only once the draft is written.
export function lotsTurningLate(lots: PromiseChangeResponse[]): Set<string> {
  return new Set(
    lots.filter((lot) => lot.after_status === 'red' && lot.before_status !== 'red').map((lot) => lot.number),
  )
}

// A placed order that ends past its lot's target date because of the draft,
// as opposed to one whose lot was late before the run already.
export function becomesLate(row: AutoPlanOrderDiffResponse, lateLots: Set<string>): boolean {
  return (row.conflicts ?? []).includes('past_target_date') && lateLots.has(row.lot_number)
}
