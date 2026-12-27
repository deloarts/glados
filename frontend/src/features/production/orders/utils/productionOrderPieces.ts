import type { ProductionOrderResponse } from '../../types/productionOrdersResponse'

/**
 * The rejected and scrapped pieces booked on an order. A reversal takes
 * back only accepted pieces, so a reversed completion and the reversal
 * itself are both left out rather than netted.
 */
export function orderRejectedAndScrap(order: Pick<ProductionOrderResponse, 'completions'>): {
  rejected: number
  scrap: number
} {
  const completions = order.completions ?? []
  const reversed = new Set(
    completions.map((c) => c.reverses_completion_id).filter((id): id is number => id != null),
  )
  let rejected = 0
  let scrap = 0
  for (const completion of completions) {
    if (completion.reverses_completion_id != null || reversed.has(completion.id)) continue
    rejected += completion.quantity_rejected
    scrap += completion.quantity_scrap ?? 0
  }
  return { rejected, scrap }
}
