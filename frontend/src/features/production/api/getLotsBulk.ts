import { chunkIds } from '@/core/api/chunkIds'
import { webApi } from '@/core/api/webRequest'

import type { LotResponse } from '../types/productionLotsResponse'

/**
 * Full lots for a set of ids, one request per 200 ids, instead of one
 * `GET /production-lots/{id}` per lot. The result holds the full lot like
 * getLot, unlike getLotsByIds, which returns list summaries. A lot that no
 * longer exists is left out rather than failing the read, and the result
 * follows the server's order, not the order of `ids`.
 *
 * With `withProductionOrders: false` every position comes with an empty
 * `production_orders`, for a page that holds the orders already. That is
 * less than two thirds of the size and spares the server the conflicts.
 */
export async function getLotsBulk(
  ids: Iterable<number>,
  options: { withProductionOrders?: boolean; signal?: AbortSignal } = {},
): Promise<LotResponse[]> {
  const chunks = chunkIds(ids)
  if (chunks.length === 0) return []

  const query = options.withProductionOrders === false ? { with_production_orders: false } : {}
  const config = options.signal ? { config: { signal: options.signal } } : {}
  // The steps are refined to the role union, see LotStepResponse.
  const pages = await Promise.all(
    chunks.map(
      (chunk) =>
        webApi.get('/production-lots/bulk', {
          query: { ids: chunk, ...query },
          ...config,
        }) as Promise<LotResponse[]>,
    ),
  )
  return pages.flat()
}
