import { chunkIds } from '@/core/api/chunkIds'
import { webApi } from '@/core/api/webRequest'

import type { LotResponse } from '../types/productionLotsResponse'

/**
 * Full lots for a set of ids, one request per 200 ids, instead of one
 * `GET /production-lots/{id}` per lot. The result holds the full lot like
 * getLot, unlike getLotsByIds, which returns list summaries. A lot that no
 * longer exists is left out rather than failing the read, and the result
 * follows the server's order, not the order of `ids`.
 */
export async function getLotsBulk(ids: Iterable<number>): Promise<LotResponse[]> {
  const chunks = chunkIds(ids)
  if (chunks.length === 0) return []

  // The steps are refined to the role union, see LotStepResponse.
  const pages = await Promise.all(
    chunks.map(
      (chunk) =>
        webApi.get('/production-lots/bulk', { query: { ids: chunk } }) as Promise<LotResponse[]>,
    ),
  )
  return pages.flat()
}
