import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { effectScope, nextTick, reactive, ref } from 'vue'
import type { Ref } from 'vue'

import type { LiveAction, LiveSignal } from '../types'

// useLiveRows watches `live.reconnectCount` via a plain property read
// (`() => live.reconnectCount`), relying on Pinia's ref-auto-unwrap on the
// store instance for that to be reactive. `reactive()` gives the same
// auto-unwrap behavior, so the fake must be wrapped in it too, not a plain
// object, or the reconnect-recovery watch below would silently never fire.
const fakeReconnectCount = ref(0)
const subscribers = new Map<string, (signal: LiveSignal) => void>()

const fakeLiveStore = reactive({
  reconnectCount: fakeReconnectCount,
  on: (resource: string, handler: (signal: LiveSignal) => void) => {
    subscribers.set(resource, handler)
    return () => subscribers.delete(resource)
  },
})

vi.mock('../liveStore', () => ({
  useLiveStore: () => fakeLiveStore,
}))

import { useLiveRows } from '../useLiveRows'

interface Row {
  id: number
  name: string
}

function emit(resource: string, id: number, action: LiveAction): void {
  subscribers.get(resource)?.({ resource, id, action, actor_id: null })
}

function setup(items: Ref<Row[]>, total: Ref<number>, bulk?: 'full' | 'visible') {
  const fetchByIds = vi.fn<(ids: number[]) => Promise<Row[]>>().mockResolvedValue([])
  const onFullRefresh = vi.fn<() => void>()
  const scope = effectScope()
  scope.run(() => {
    useLiveRows<Row>({ resource: 'orders', items, total, fetchByIds, onFullRefresh, bulk })
  })
  return { fetchByIds, onFullRefresh, scope }
}

describe('useLiveRows', () => {
  beforeEach(() => {
    fakeReconnectCount.value = 0
    subscribers.clear()
    vi.useFakeTimers()
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  it('ignores an updated signal for a row not currently visible', async () => {
    const items = ref<Row[]>([{ id: 1, name: 'a' }])
    const total = ref(1)
    const { fetchByIds, scope } = setup(items, total)

    emit('orders', 999, 'updated')
    await vi.advanceTimersByTimeAsync(1000)

    expect(fetchByIds).not.toHaveBeenCalled()
    scope.stop()
  })

  it('coalesces two updated signals within the window into one fetchByIds call with both ids', async () => {
    const items = ref<Row[]>([
      { id: 1, name: 'a' },
      { id: 2, name: 'b' },
    ])
    const total = ref(2)
    const { fetchByIds, scope } = setup(items, total)

    emit('orders', 1, 'updated')
    emit('orders', 2, 'updated')
    await vi.advanceTimersByTimeAsync(300)

    expect(fetchByIds).toHaveBeenCalledTimes(1)
    expect(fetchByIds.mock.calls[0]![0].sort()).toEqual([1, 2])
    scope.stop()
  })

  it('replaces a row in place at its existing index, leaving others untouched', async () => {
    const items = ref<Row[]>([
      { id: 1, name: 'a' },
      { id: 2, name: 'b' },
    ])
    const total = ref(2)
    const { fetchByIds, onFullRefresh, scope } = setup(items, total)
    fetchByIds.mockResolvedValue([{ id: 2, name: 'b2' }])

    emit('orders', 2, 'updated')
    await vi.advanceTimersByTimeAsync(300)

    expect(items.value[0]).toEqual({ id: 1, name: 'a' })
    expect(items.value[1]).toEqual({ id: 2, name: 'b2' })
    expect(onFullRefresh).not.toHaveBeenCalled()
    scope.stop()
  })

  it('falls back to a full refresh when a requested id is missing from the response', async () => {
    const items = ref<Row[]>([{ id: 1, name: 'a' }])
    const total = ref(1)
    const { onFullRefresh, scope } = setup(items, total)
    // fetchByIds already resolves [] via setup(): simulates the row
    // having left the filtered set (e.g. a status change).

    emit('orders', 1, 'updated')
    await vi.advanceTimersByTimeAsync(300)

    expect(onFullRefresh).toHaveBeenCalledTimes(1)
    scope.stop()
  })

  it('deleted splices the row and decrements total, with no fetch at all', () => {
    const items = ref<Row[]>([
      { id: 1, name: 'a' },
      { id: 2, name: 'b' },
    ])
    const total = ref(2)
    const { fetchByIds, scope } = setup(items, total)

    emit('orders', 1, 'deleted')

    expect(items.value).toEqual([{ id: 2, name: 'b' }])
    expect(total.value).toBe(1)
    expect(fetchByIds).not.toHaveBeenCalled()
    scope.stop()
  })

  it('deleted for an id not present is a no-op, total never goes negative', () => {
    const items = ref<Row[]>([{ id: 1, name: 'a' }])
    const total = ref(0) // already inconsistent on purpose, guards Math.max(0, ...)
    const { scope } = setup(items, total)

    emit('orders', 999, 'deleted')

    expect(items.value).toEqual([{ id: 1, name: 'a' }])
    expect(total.value).toBe(0)
    scope.stop()
  })

  it('created triggers an immediate full refresh without touching fetchByIds', () => {
    const items = ref<Row[]>([])
    const total = ref(0)
    const { fetchByIds, onFullRefresh, scope } = setup(items, total)

    emit('orders', 5, 'created')

    expect(onFullRefresh).toHaveBeenCalledTimes(1)
    expect(fetchByIds).not.toHaveBeenCalled()
    scope.stop()
  })

  it('bulk triggers an immediate full refresh', () => {
    const items = ref<Row[]>([])
    const total = ref(0)
    const { onFullRefresh, scope } = setup(items, total)

    emit('orders', 0, 'bulk')

    expect(onFullRefresh).toHaveBeenCalledTimes(1)
    scope.stop()
  })

  it('bulk refetches only the visible rows in place when asked to', async () => {
    const items = ref<Row[]>([
      { id: 1, name: 'a' },
      { id: 2, name: 'b' },
    ])
    const total = ref(40)
    const { fetchByIds, onFullRefresh, scope } = setup(items, total, 'visible')
    fetchByIds.mockResolvedValue([
      { id: 1, name: 'a2' },
      { id: 2, name: 'b2' },
    ])

    emit('orders', 0, 'bulk')
    await vi.runAllTimersAsync()

    expect(fetchByIds).toHaveBeenCalledWith([1, 2])
    expect(items.value.map((row) => row.name)).toEqual(['a2', 'b2'])
    expect(onFullRefresh).not.toHaveBeenCalled()
    scope.stop()
  })

  it('falls back to a full refresh when a bulk refetch misses a visible row', async () => {
    const items = ref<Row[]>([
      { id: 1, name: 'a' },
      { id: 2, name: 'b' },
    ])
    const total = ref(2)
    const { fetchByIds, onFullRefresh, scope } = setup(items, total, 'visible')
    fetchByIds.mockResolvedValue([{ id: 1, name: 'a2' }])

    emit('orders', 0, 'bulk')
    await vi.runAllTimersAsync()

    expect(onFullRefresh).toHaveBeenCalledTimes(1)
    scope.stop()
  })

  it('a signal for a different resource is not dispatched to this subscription', () => {
    const items = ref<Row[]>([{ id: 1, name: 'a' }])
    const total = ref(1)
    const { onFullRefresh, scope } = setup(items, total)

    emit('production-lots', 1, 'created')

    expect(onFullRefresh).not.toHaveBeenCalled()
    scope.stop()
  })

  it('a reconnectCount bump triggers a full refresh (missed-update recovery)', async () => {
    const items = ref<Row[]>([])
    const total = ref(0)
    const { onFullRefresh, scope } = setup(items, total)

    fakeReconnectCount.value++
    await nextTick()

    expect(onFullRefresh).toHaveBeenCalledTimes(1)
    scope.stop()
  })

  it('unsubscribes on scope dispose - a later signal is silently ignored', () => {
    const items = ref<Row[]>([{ id: 1, name: 'a' }])
    const total = ref(1)
    const { scope } = setup(items, total)
    scope.stop()

    emit('orders', 1, 'deleted')

    expect(items.value).toEqual([{ id: 1, name: 'a' }])
  })

  describe('with a quiet refresh', () => {
    function setupQuiet(items: Ref<Row[]>, total: Ref<number>) {
      const fetchByIds = vi.fn<(ids: number[]) => Promise<Row[]>>().mockResolvedValue([])
      const onFullRefresh = vi.fn<() => void>()
      const onQuietRefresh = vi.fn<() => void>()
      const scope = effectScope()
      scope.run(() => {
        useLiveRows<Row>({
          resource: 'orders',
          items,
          total,
          fetchByIds,
          onFullRefresh,
          onQuietRefresh,
        })
      })
      return { fetchByIds, onFullRefresh, onQuietRefresh, scope }
    }

    it('removes a row that left the filters in place and tops the page up quietly', async () => {
      const items = ref<Row[]>([
        { id: 1, name: 'a' },
        { id: 2, name: 'b' },
      ])
      const total = ref(40)
      const { onFullRefresh, onQuietRefresh, scope } = setupQuiet(items, total)

      emit('orders', 1, 'updated')
      await vi.advanceTimersByTimeAsync(1000)

      expect(items.value.map((row) => row.id)).toEqual([2])
      expect(total.value).toBe(39)
      expect(onQuietRefresh).toHaveBeenCalledTimes(1)
      expect(onFullRefresh).not.toHaveBeenCalled()
      scope.stop()
    })

    it('reloads once for several created rows and the changes beside them', async () => {
      const items = ref<Row[]>([{ id: 1, name: 'a' }])
      const { fetchByIds, onFullRefresh, onQuietRefresh, scope } = setupQuiet(items, ref(1))

      emit('orders', 1, 'updated')
      emit('orders', 8, 'created')
      emit('orders', 9, 'created')
      await vi.advanceTimersByTimeAsync(1000)

      expect(onQuietRefresh).toHaveBeenCalledTimes(1)
      expect(fetchByIds).not.toHaveBeenCalled()
      expect(onFullRefresh).not.toHaveBeenCalled()
      scope.stop()
    })

    it('still refreshes in full after a reconnect', async () => {
      const { onFullRefresh, onQuietRefresh, scope } = setupQuiet(ref([]), ref(0))

      fakeReconnectCount.value++
      await nextTick()

      expect(onFullRefresh).toHaveBeenCalledTimes(1)
      expect(onQuietRefresh).not.toHaveBeenCalled()
      scope.stop()
    })
  })

  describe('a burst of full refreshes', () => {
    it('reloads twice for fifty created rows of one frame', async () => {
      const { onFullRefresh, scope } = setup(ref<Row[]>([]), ref(0))

      for (let id = 1; id <= 50; id++) emit('orders', id, 'created')
      expect(onFullRefresh).toHaveBeenCalledTimes(1)

      await vi.advanceTimersByTimeAsync(5000)
      expect(onFullRefresh).toHaveBeenCalledTimes(2)
      scope.stop()
    })

    it('reloads once for a single created row, and again for one after the window', async () => {
      const { onFullRefresh, scope } = setup(ref<Row[]>([]), ref(0))

      emit('orders', 1, 'created')
      await vi.advanceTimersByTimeAsync(250)
      expect(onFullRefresh).toHaveBeenCalledTimes(1)

      emit('orders', 2, 'created')
      expect(onFullRefresh).toHaveBeenCalledTimes(2)
      scope.stop()
    })

    it('shares the window between created and bulk signals', async () => {
      const { onFullRefresh, scope } = setup(ref<Row[]>([]), ref(0))

      emit('orders', 1, 'created')
      emit('orders', 0, 'bulk')
      expect(onFullRefresh).toHaveBeenCalledTimes(1)

      await vi.advanceTimersByTimeAsync(250)
      expect(onFullRefresh).toHaveBeenCalledTimes(2)
      scope.stop()
    })

    it('does not reload after its scope ended', async () => {
      const { onFullRefresh, scope } = setup(ref<Row[]>([]), ref(0))

      emit('orders', 1, 'created')
      emit('orders', 2, 'created')
      scope.stop()
      await vi.advanceTimersByTimeAsync(1000)

      expect(onFullRefresh).toHaveBeenCalledTimes(1)
    })
  })
})
