import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { effectScope } from 'vue'

import type { LiveAction, LiveSignal } from '@/core/realtime/types'

const subscribers = new Map<string, (signal: LiveSignal) => void>()

vi.mock('@/core/realtime/liveStore', () => ({
  useLiveStore: () => ({
    on: (resource: string, handler: (signal: LiveSignal) => void) => {
      subscribers.set(resource, handler)
      return () => subscribers.delete(resource)
    },
  }),
}))

import { LiveResource } from '@/core/realtime/resources'
import { useLiveOrderLots } from '../useLiveOrderLots'

function emit(id: number, action: LiveAction): void {
  subscribers.get(LiveResource.PRODUCTION_LOTS)?.({
    resource: LiveResource.PRODUCTION_LOTS,
    id,
    action,
    actor_id: null,
  })
}

function setup(visible: number[]) {
  const refetch = vi.fn<(ids: number[]) => Promise<unknown>>().mockResolvedValue(undefined)
  const scope = effectScope()
  scope.run(() => useLiveOrderLots({ visibleLotIds: () => visible, refetch }))
  return { refetch, scope }
}

describe('useLiveOrderLots', () => {
  beforeEach(() => {
    subscribers.clear()
    vi.useFakeTimers()
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  it('reloads only the changed lots a row shows, in one request', async () => {
    const { refetch, scope } = setup([1, 2, 3])

    emit(2, 'updated')
    emit(9, 'updated')
    emit(3, 'updated')
    await vi.runAllTimersAsync()

    expect(refetch).toHaveBeenCalledTimes(1)
    expect(refetch).toHaveBeenCalledWith([2, 3])
    scope.stop()
  })

  it('reloads the lots shown once for a bulk signal', async () => {
    const { refetch, scope } = setup([1, 2, 1])

    emit(0, 'bulk')
    emit(2, 'updated')
    await vi.runAllTimersAsync()

    expect(refetch).toHaveBeenCalledTimes(1)
    expect(refetch).toHaveBeenCalledWith([1, 2])
    scope.stop()
  })

  it('fetches nothing for a lot no row shows', async () => {
    const { refetch, scope } = setup([1])

    emit(5, 'updated')
    emit(5, 'deleted')
    await vi.runAllTimersAsync()

    expect(refetch).not.toHaveBeenCalled()
    scope.stop()
  })

  it('stops listening once its scope ends', () => {
    const { scope } = setup([1])

    scope.stop()

    expect(subscribers.has(LiveResource.PRODUCTION_LOTS)).toBe(false)
  })
})
