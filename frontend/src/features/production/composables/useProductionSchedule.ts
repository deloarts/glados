import { computed, effectScope, onMounted, onUnmounted, ref, watch } from 'vue'

import { LiveResource } from '@/core/realtime/resources'
import { useLiveRefresh } from '@/core/realtime/useLiveRefresh'
import { useProductionQueueStore } from '../stores/productionQueueStore'
import { getLotsBulk } from '../api/getLotsBulk'
import { getOrdersByIds } from '@/features/orders'
import { isActiveProductionOrder } from '../utils/productionPlanningTasks'
import type { EffectScope, Ref } from 'vue'
import type { LotResponse } from '../types/productionLotsResponse'

// Lot detail for every lot referenced by an active order, plus each external
// position's ordered_date from its order. Shared by the planning gantt, the
// queue board, the dashboard and the todo list so all agree on the schedule.
//
// The lots come from the bulk read, because the list endpoint's summary
// positions lack sequence, steps and supplier_name, which the schedule needs.
// Orders are batched.
//
// The schedule reads a lot's positions, steps and supplier dates, never the
// state of an order, which comes from the store. So a change to the orders
// reloads the lots only when the set of active lots changed, and a change to
// a lot or a purchase order reloads them through its own live signal.

type QueueStore = ReturnType<typeof useProductionQueueStore>

interface SharedSchedule {
  lotsById: Ref<Map<number, LotResponse>>
  orderedDateByPositionId: Ref<Map<number, string | null>>
  loading: Ref<boolean>
  refresh: () => Promise<void>
  acquire: () => void
  release: () => void
}

// One schedule per queue store, which means one per app. Every view on a
// page reads the same lots, and a change to the orders reloads them once
// instead of once per view. Keyed by the store so a fresh Pinia, as each
// spec creates, gets a fresh schedule.
const schedules = new WeakMap<QueueStore, SharedSchedule>()

function createSchedule(store: QueueStore): SharedSchedule {
  const lotsById = ref(new Map<number, LotResponse>())
  const orderedDateByPositionId = ref(new Map<number, string | null>())
  const loading = ref(false)

  // Bumped per call, so a refresh that finds a newer one started after an
  // await drops its stale result.
  let refreshToken = 0
  // Stops the lots read under way, which is large, once a newer one starts
  // or the last view leaves.
  let abortLots: AbortController | null = null
  let consumers = 0
  let scope: EffectScope | null = null
  // The active lot ids the loaded lots belong to, sorted and joined.
  let loadedKey: string | null = null

  function activeLotIds(): number[] {
    const ids = new Set(store.orders.filter(isActiveProductionOrder).map((order) => order.lot_id))
    return [...ids].sort((a, b) => a - b)
  }

  async function refresh(): Promise<void> {
    const token = ++refreshToken
    const lotIds = activeLotIds()
    abortLots?.abort()
    const abort = new AbortController()
    abortLots = abort
    loading.value = true
    try {
      const fetched = await getLotsBulk(lotIds, {
        withProductionOrders: false,
        signal: abort.signal,
      })
      if (token !== refreshToken) return

      lotsById.value = new Map(fetched.map((lot) => [lot.id, lot]))
      loadedKey = lotIds.join(',')

      const externalPositions = fetched.flatMap((lot) =>
        (lot.positions ?? []).filter((p) => p.kind === 'external'),
      )
      const orderIds = [
        ...new Set(
          externalPositions.map((p) => p.order_id).filter((id): id is number => id != null),
        ),
      ]
      const orders = await getOrdersByIds(orderIds)
      if (token !== refreshToken) return

      const orderById = new Map(orders.map((o) => [o.id, o]))

      const nextOrderedDates = new Map<number, string | null>()
      for (const position of externalPositions) {
        const order = position.order_id != null ? orderById.get(position.order_id) : undefined
        const item = order?.items?.find((i) => i.lot_position_id === position.id)
        nextOrderedDates.set(position.id, item?.ordered_date ?? order?.ordered_date ?? null)
      }
      orderedDateByPositionId.value = nextOrderedDates
    } catch (error) {
      // An aborted read was superseded or nobody shows it any more.
      if (!abort.signal.aborted) throw error
    } finally {
      if (token === refreshToken) loading.value = false
    }
  }

  // Nobody awaits a load. A failed one is swallowed like the board's live
  // re-sync: the last lots stay, and the next change tries again.
  function refreshInBackground(): void {
    refresh().catch(() => {})
  }

  // A pin, a reorder or a status change keeps the same lots, so only a new
  // or a finished lot reloads them.
  function onOrdersChanged(): void {
    if (activeLotIds().join(',') === loadedKey) return
    refreshInBackground()
  }

  function clear(): void {
    lotsById.value = new Map()
    orderedDateByPositionId.value = new Map()
    loadedKey = null
  }

  // The first view to mount starts the watch on the orders and the live
  // signals, and re-reads the lots. The lots of an earlier visit stay on
  // screen meanwhile, so a page shown again needs no wait. After a logout
  // the store holds no orders, and the lots of the ended session go.
  function acquire(): void {
    consumers++
    if (consumers > 1) return
    if (store.orders.length === 0) clear()
    scope = effectScope(true)
    scope.run(() => {
      watch(() => store.orders, onOrdersChanged)
      useLiveRefresh([LiveResource.PRODUCTION_LOTS, LiveResource.ORDERS], refresh)
    })
    refreshInBackground()
  }

  // The last view to unmount stops the watch and the signals. The lots stay
  // for the next visit.
  function release(): void {
    consumers = Math.max(0, consumers - 1)
    if (consumers > 0) return
    scope?.stop()
    scope = null
    refreshToken++
    abortLots?.abort()
    abortLots = null
    loading.value = false
  }

  return { lotsById, orderedDateByPositionId, loading, refresh, acquire, release }
}

export function useProductionSchedule() {
  const store = useProductionQueueStore()
  let schedule = schedules.get(store)
  if (!schedule) {
    schedule = createSchedule(store)
    schedules.set(store, schedule)
  }
  const { lotsById, orderedDateByPositionId, loading, refresh, acquire, release } = schedule

  onMounted(acquire)
  onUnmounted(release)

  // Whether every active order's lot is loaded. Until then a card cannot
  // name its position, its method or its column.
  const complete = computed(() =>
    store.orders.filter(isActiveProductionOrder).every((order) => lotsById.value.has(order.lot_id)),
  )

  return { lotsById, orderedDateByPositionId, loading, complete, refresh }
}
