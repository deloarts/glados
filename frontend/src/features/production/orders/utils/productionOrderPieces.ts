import type { ProductionOrderResponse } from '../../types/productionOrdersResponse'

/**
 * What happened to the rejected pieces of an order. Every rejected piece is
 * either reworked or scrapped, so the two are parts of the rejected total
 * and `undecided` is what neither accounts for. A reversal takes back only
 * accepted pieces, so a reversed completion and the reversal itself are both
 * left out rather than netted.
 */
export function orderPieceLosses(order: Pick<ProductionOrderResponse, 'completions'>): {
  scrap: number
  rework: number
  undecided: number
} {
  const completions = order.completions ?? []
  const reversed = new Set(
    completions.map((c) => c.reverses_completion_id).filter((id): id is number => id != null),
  )
  let rejected = 0
  let scrap = 0
  let rework = 0
  for (const completion of completions) {
    if (completion.reverses_completion_id != null || reversed.has(completion.id)) continue
    rejected += completion.quantity_rejected
    scrap += completion.quantity_scrap ?? 0
    rework += completion.quantity_rework ?? 0
  }
  return { scrap, rework, undecided: Math.max(0, rejected - scrap - rework) }
}
