import type { LotResponse } from '../../types/productionLotsResponse'

/** Whether the lot names the item it is made from, so its source can open. */
export function hasSourceItem(lot: LotResponse | null): lot is LotResponse {
  if (!lot) return false
  return (
    lot.source_item_id !== null ||
    lot.source_made_item_id !== null ||
    lot.source_bought_item_id !== null
  )
}
