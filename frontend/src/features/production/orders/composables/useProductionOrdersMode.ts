import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { useCurrentUserStore } from '@/core/stores/currentUserStore'
import { safeStorage } from '@/core/utils/safeStorage'

export type ProductionOrdersMode = 'list' | 'board'

export const PRODUCTION_ORDERS_PATH = '/production/orders'
export const PRODUCTION_ORDERS_BOARD_PATH = '/production/orders/board'
export const PRODUCTION_ORDERS_BOARD_ROUTE = 'ProductionOrdersBoard'

const STORAGE_KEY = 'glados.productionOrders.mode'

/**
 * The production orders tab's two modes, the list and the board, each with
 * a route of its own. The list is the default; the mode picked last is
 * remembered per user in this browser, so the tab opens on the board again
 * for a planner who works there. Storage is best effort through
 * safeStorage: without it the tab opens on the list.
 */
export function useProductionOrdersMode() {
  const route = useRoute()
  const router = useRouter()
  const currentUser = useCurrentUserStore()

  function storageKey(): string {
    const id = currentUser.user?.id
    return id == null ? STORAGE_KEY : `${STORAGE_KEY}.${id}`
  }

  const mode = computed<ProductionOrdersMode>(() =>
    route.name === PRODUCTION_ORDERS_BOARD_ROUTE ? 'board' : 'list',
  )

  function setMode(next: ProductionOrdersMode): void {
    safeStorage.set(storageKey(), next)
    if (next === mode.value) return
    void router.push(next === 'board' ? PRODUCTION_ORDERS_BOARD_PATH : PRODUCTION_ORDERS_PATH)
  }

  /**
   * Moves the list to the board when the board was picked last, and says
   * whether it did, so the list need not load what it will not show. A link
   * that brings a filter for the list stays on the list.
   */
  function restoreMode(): boolean {
    if (route.query.inspections !== undefined) return false
    if (mode.value !== 'list' || safeStorage.get(storageKey()) !== 'board') return false
    void router.replace(PRODUCTION_ORDERS_BOARD_PATH)
    return true
  }

  return { mode, setMode, restoreMode }
}
