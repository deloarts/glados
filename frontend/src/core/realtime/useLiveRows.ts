import { onScopeDispose, watch } from 'vue'
import type { Ref } from 'vue'

import { useLiveStore } from './liveStore'
import { LIVE_COALESCE_MS } from './constants'
import type { LiveSignal } from './types'

interface RowLike {
  id: number
}

export interface UseLiveRowsOptions<T extends RowLike> {
  /** LiveResource value this table subscribes to. */
  resource: string
  items: Ref<T[]>
  total: Ref<number>
  /**
   * Refetch exactly these rows through the resource's list endpoint,
   * using the table's *current filters* but no skip/limit/order_by. The
   * caller owns buildFilterParams(). The response's own `total` is the
   * count of matching ids, not the table total, and must be ignored.
   */
  fetchByIds: (ids: number[]) => Promise<T[]>
  /**
   * Full foreground refetch (the table's existing fetchItems), used for
   * creates, bulk collapses, and missed-update recovery after a
   * reconnect. These are expected to show the normal loading state. The
   * first signal of a burst reloads at once, the rest of it at most once
   * more per coalescing window, since one save can create fifty rows.
   */
  onFullRefresh: () => void
  /**
   * What a bulk signal does. 'full' (the default) refetches the whole table.
   * 'visible' refetches only the rows on screen in place, for a table whose
   * bulk signals mostly come from a recompute that touches many rows at once
   * and rarely adds or removes one. A row that left the filtered set still
   * falls back to the full refresh.
   */
  bulk?: 'full' | 'visible'
  /**
   * Reloads the page without the loading state, for a table that must not
   * flash while someone works in it. With it, a row that left the filtered
   * set disappears at once and the page is topped up in the background, and
   * a created row arrives the same way. Signals inside one coalescing window
   * share a single reload. A reconnect still runs the full refresh.
   */
  onQuietRefresh?: () => void
}

/**
 * Wires one table's `items`/`total` to live row-sync signals for
 * `resource`. Call from the component that owns buildParams()/fetchItems()
 * (the table itself, or its wrapping view for resources like production
 * lots) so the subscription's lifetime is exactly the table's mount
 * lifetime.
 *
 * Deliberately does not suppress signals whose actor_id is the current
 * user: a user with two tabs open on the same table would otherwise watch
 * one of them go stale after editing from the other.
 */
export function useLiveRows<T extends RowLike>(options: UseLiveRowsOptions<T>): void {
  const live = useLiveStore()

  const pending = new Set<number>()
  let reloadPending = false
  let flushTimer: ReturnType<typeof setTimeout> | null = null
  let refreshWindow: ReturnType<typeof setTimeout> | null = null
  let refreshAgain = false

  function requestFullRefresh(): void {
    if (refreshWindow) {
      refreshAgain = true
      return
    }
    refreshWindow = setTimeout(() => {
      refreshWindow = null
      if (!refreshAgain) return
      refreshAgain = false
      requestFullRefresh()
    }, LIVE_COALESCE_MS)
    options.onFullRefresh()
  }

  function scheduleFlush(): void {
    if (flushTimer) return
    flushTimer = setTimeout(() => {
      flushTimer = null
      void flush()
    }, LIVE_COALESCE_MS)
  }

  async function flush(): Promise<void> {
    const ids = [...pending]
    pending.clear()
    if (reloadPending) {
      // The reloaded page brings the changed rows along.
      reloadPending = false
      options.onQuietRefresh?.()
      return
    }
    if (ids.length === 0) return

    let rows: T[]
    try {
      rows = await options.fetchByIds(ids)
    } catch {
      // Transient failure; the next signal (or a reconnect) retries.
      return
    }

    const found = new Set(rows.map((row) => row.id))
    for (const row of rows) {
      const index = options.items.value.findIndex((item) => item.id === row.id)
      if (index !== -1) options.items.value[index] = row
    }

    // A requested id missing from the response means the row left the
    // filtered set (a field it's grouped/filtered on changed); position
    // under the current sort/pagination is unknowable client-side, so
    // reload the page rather than guessing.
    const left = new Set(ids.filter((id) => !found.has(id)))
    if (left.size === 0) return
    if (!options.onQuietRefresh) {
      requestFullRefresh()
      return
    }
    const kept = options.items.value.filter((item) => !left.has(item.id))
    options.total.value = Math.max(0, options.total.value - (options.items.value.length - kept.length))
    options.items.value = kept
    options.onQuietRefresh()
  }

  function handleSignal(signal: LiveSignal): void {
    switch (signal.action) {
      case 'deleted': {
        const index = options.items.value.findIndex((item) => item.id === signal.id)
        if (index !== -1) {
          options.items.value.splice(index, 1)
          options.total.value = Math.max(0, options.total.value - 1)
        }
        break
      }
      case 'bulk':
        if (options.bulk === 'visible') {
          for (const item of options.items.value) pending.add(item.id)
          scheduleFlush()
        } else {
          requestFullRefresh()
        }
        break
      case 'created':
        if (options.onQuietRefresh) {
          reloadPending = true
          scheduleFlush()
        } else {
          requestFullRefresh()
        }
        break
      case 'updated': {
        // The big win: a table showing 25 of 5000 rows discards ~99.5% of
        // signals with zero network call.
        const isVisible = options.items.value.some((item) => item.id === signal.id)
        if (!isVisible) return
        pending.add(signal.id)
        scheduleFlush()
        break
      }
    }
  }

  const unsubscribe = live.on(options.resource, handleSignal)

  // Recovery for whatever was missed while disconnected.
  watch(
    () => live.reconnectCount,
    () => options.onFullRefresh(),
  )

  onScopeDispose(() => {
    unsubscribe()
    if (flushTimer) {
      clearTimeout(flushTimer)
      flushTimer = null
    }
    if (refreshWindow) {
      clearTimeout(refreshWindow)
      refreshWindow = null
    }
  })
}
