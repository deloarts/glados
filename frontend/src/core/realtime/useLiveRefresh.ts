import { onScopeDispose, watch } from 'vue'

import { useLiveStore } from './liveStore'
import { LIVE_REFETCH_LIMIT_MS } from './constants'
import type { LiveSignal } from './types'

export interface UseLiveRefreshOptions {
  /** Quiet period after the last signal before the refetch runs. */
  debounceMs?: number
  /** Only a signal this accepts schedules a refetch, for views showing part of a resource. */
  filter?: (signal: LiveSignal) => boolean
  /**
   * While this answers true, as during the view's own save and reload, the
   * signals are held and replayed as one refetch once it answers false.
   */
  paused?: () => boolean
}

/**
 * For derived/aggregated views with no stable per-row list endpoint (WIP,
 * capacity, queue, planning Gantt, timelines, lot detail); there's no row
 * to patch, so any signal on a watched resource just debounces one full
 * `refetch()`. Coarser than useLiveRows on purpose.
 *
 * No second refetch starts while one runs. A signal or a reconnect that comes
 * meanwhile runs one more right after it, so a slow server gets one request
 * per view at a time. This needs a `refetch` that returns its promise.
 *
 * After the live stream reconnects, the view refetches once right away to
 * pick up whatever changed while it was disconnected. A refetch that fails
 * is dropped quietly, since the next signal or reconnect retries it.
 */
export function useLiveRefresh(
  resources: string[],
  refetch: () => unknown,
  options: UseLiveRefreshOptions = {},
): void {
  const { debounceMs = 500, filter, paused } = options
  const live = useLiveStore()

  let timer: ReturnType<typeof setTimeout> | null = null
  // A signal arrived while paused.
  let held = false
  // The refetch started here that has not come back, and whether another one
  // is due after it.
  let running: symbol | null = null
  let again = false
  let limitTimer: ReturnType<typeof setTimeout> | null = null

  function cancelScheduled(): void {
    if (timer) {
      clearTimeout(timer)
      timer = null
    }
  }

  function clearRunning(): void {
    running = null
    if (limitTimer) {
      clearTimeout(limitTimer)
      limitTimer = null
    }
  }

  function runRefetch(): void {
    if (running) {
      again = true
      return
    }
    const run = Symbol('refetch')
    running = run
    const settled = () => {
      // Given up on, or the view is gone.
      if (running !== run) return
      clearRunning()
      if (!again) return
      again = false
      // This run brings along what a scheduled one was waiting for.
      cancelScheduled()
      if (paused?.()) held = true
      else runRefetch()
    }
    // The client has no timeout, and a request that never comes back must
    // not end the live updates of the view.
    limitTimer = setTimeout(settled, LIVE_REFETCH_LIMIT_MS)
    try {
      Promise.resolve(refetch()).then(settled, settled)
    } catch {
      // A synchronous throw is dropped like a rejection.
      settled()
    }
  }

  function schedule(): void {
    cancelScheduled()
    if (paused?.()) {
      held = true
      return
    }
    timer = setTimeout(() => {
      timer = null
      if (paused?.()) held = true
      else runRefetch()
    }, debounceMs)
  }

  function scheduleRefetch(signal: LiveSignal): void {
    if (filter && !filter(signal)) return
    schedule()
  }

  const unsubscribes = resources.map((resource) => live.on(resource, scheduleRefetch))

  if (paused) {
    watch(paused, (isPaused) => {
      if (isPaused || !held) return
      held = false
      schedule()
    })
  }

  watch(
    () => live.reconnectCount,
    () => {
      cancelScheduled()
      held = false
      runRefetch()
    },
  )

  onScopeDispose(() => {
    unsubscribes.forEach((unsubscribe) => unsubscribe())
    cancelScheduled()
    clearRunning()
  })
}
