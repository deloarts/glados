import { ref } from 'vue'

import { chunkIds } from '@/core/api/chunkIds'
import { onLogoutReset } from '@/core/stores/resetOnLogout'
import { sourceItemsApi } from '@/features/source-items'
import type { SourceItemResponse } from '@/features/source-items'

// Module-scope cache of source items by id, shared by every caller.
const cache = ref(new Map<number, SourceItemResponse>())
// Ids queued or in flight, so a card that renders again asks only once.
const pending = new Set<number>()
// Ids asked for since the last flush. A board renders its cards in one tick,
// so they all land here and go out together.
let queued: number[] = []

// One list request per 200 ids instead of one per item. A failed request
// leaves its ids uncached, so the next resolve() asks again.
function flush(): void {
  const ids = queued
  queued = []
  for (const chunk of chunkIds(ids)) {
    sourceItemsApi
      .list({ ids: chunk, limit: chunk.length })
      .then((page) => {
        for (const item of page.items) cache.value.set(item.id, item)
      })
      .catch(() => {})
      .finally(() => {
        for (const id of chunk) pending.delete(id)
      })
  }
}

onLogoutReset('sourceMaterialCache', () => {
  cache.value.clear()
  pending.clear()
  queued = []
})

export function useSourceMaterialCache() {
  // Returns the cached item or null and queues a background fetch that
  // fills the cache. A failed fetch leaves the id uncached, so the caller
  // keeps showing nothing and the next resolve() asks again.
  function resolve(sourceItemId: number | null): SourceItemResponse | null {
    if (sourceItemId === null) return null
    const cached = cache.value.get(sourceItemId)
    if (cached) return cached
    if (!pending.has(sourceItemId)) {
      pending.add(sourceItemId)
      if (queued.length === 0) queueMicrotask(flush)
      queued.push(sourceItemId)
    }
    return null
  }

  return { resolve }
}
