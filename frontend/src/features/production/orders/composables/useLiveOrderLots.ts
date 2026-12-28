import { onScopeDispose } from 'vue'

import { LIVE_COALESCE_MS } from '@/core/realtime/constants'
import { useLiveStore } from '@/core/realtime/liveStore'
import { LiveResource } from '@/core/realtime/resources'

import type { LiveSignal } from '@/core/realtime/types'

export interface UseLiveOrderLotsOptions {
  /** The lots behind the rows shown right now. */
  visibleLotIds: () => Iterable<number>
  /** Reloads exactly these lots. */
  refetch: (ids: number[]) => Promise<unknown>
}

/**
 * Keeps the lots behind the visible rows of the orders list current. A
 * changed lot is reloaded alone when a row shows it, and a bulk signal,
 * which names no lot, reloads the lots of the rows shown. Signals inside
 * one coalescing window go out as a single request, and a lot no row shows
 * is never fetched.
 */
export function useLiveOrderLots(options: UseLiveOrderLotsOptions): void {
  const live = useLiveStore()
  const pending = new Set<number>()
  let timer: ReturnType<typeof setTimeout> | null = null

  function flush(): void {
    timer = null
    const ids = [...pending]
    pending.clear()
    if (ids.length === 0) return
    // A failed reload leaves the lots as they were; the next signal retries.
    options.refetch(ids).catch(() => {})
  }

  function queue(ids: Iterable<number>): void {
    for (const id of ids) pending.add(id)
    if (pending.size > 0 && !timer) timer = setTimeout(flush, LIVE_COALESCE_MS)
  }

  function handleSignal(signal: LiveSignal): void {
    const visible = new Set(options.visibleLotIds())
    if (signal.action === 'bulk') queue(visible)
    else if (signal.action === 'updated' && visible.has(signal.id)) queue([signal.id])
  }

  const unsubscribe = live.on(LiveResource.PRODUCTION_LOTS, handleSignal)

  onScopeDispose(() => {
    unsubscribe()
    if (timer) clearTimeout(timer)
  })
}
