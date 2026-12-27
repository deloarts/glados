import { ref } from 'vue'
import { defineStore } from 'pinia'

import { useSequencedFetch } from '@/core/composables/useSequencedFetch'
import { getLotsBulk } from '../../api/getLotsBulk'
import { getProductionOrders } from '../../api/getProductionOrders'

import type { ProductionOrderFilterParams } from '../../types/productionOrdersRequest'
import type { ProductionOrderResponse } from '../../types/productionOrdersResponse'
import type { LotResponse } from '../../types/productionLotsResponse'

interface ListPage {
  items: ProductionOrderResponse[]
  total: number
  lots: LotResponse[]
}

// The rows are the orders, so the lots come without theirs.
function fetchLots(ids: Iterable<number>): Promise<LotResponse[]> {
  return getLotsBulk(ids, { withProductionOrders: false })
}

// One page of orders and the lots behind them: the project, the
// customer, the source material and the position's steps live on the lot.
async function fetchPage(params: ProductionOrderFilterParams): Promise<ListPage> {
  const page = await getProductionOrders(params)
  const lots = await fetchLots(new Set(page.items.map((order) => order.lot_id)))
  return { items: page.items, total: page.total, lots }
}

/**
 * The rows of the production orders list. A page swaps in together with its
 * lots, so a row never shows without the lot its groups and cells read.
 */
export const useProductionOrdersListStore = defineStore('productionOrdersList', () => {
  const { loading, error, run } = useSequencedFetch(fetchPage)
  // A reload in the background, sequenced on its own so it never raises
  // `loading`. A page the user asked for discards one still in flight.
  const quiet = useSequencedFetch(fetchPage)
  const items = ref<ProductionOrderResponse[]>([])
  const total = ref(0)
  const lotsById = ref(new Map<number, LotResponse>())
  const refreshTrigger = ref(0)

  function mergeLots(lots: LotResponse[]): void {
    if (lots.length === 0) return
    const next = new Map(lotsById.value)
    for (const lot of lots) next.set(lot.id, lot)
    lotsById.value = next
  }

  function showPage(page: ListPage | undefined): void {
    if (!page) return
    items.value = page.items
    total.value = page.total
    lotsById.value = new Map(page.lots.map((lot) => [lot.id, lot]))
  }

  async function refresh(params: ProductionOrderFilterParams): Promise<void> {
    quiet.invalidate()
    showPage(await run(params))
  }

  /** Reloads the page behind the rows shown, without the loading state. */
  async function refreshQuietly(params: ProductionOrderFilterParams): Promise<void> {
    showPage(await quiet.run(params))
  }

  /**
   * Rows refetched on their own, such as by a live update, together with the
   * lots that are not loaded yet.
   */
  async function fetchRows(params: ProductionOrderFilterParams): Promise<ProductionOrderResponse[]> {
    const page = await getProductionOrders(params)
    const missing = new Set(
      page.items.map((order) => order.lot_id).filter((id) => !lotsById.value.has(id)),
    )
    mergeLots(await fetchLots(missing))
    return page.items
  }

  /**
   * Swaps in the orders a mutation returned for the rows that show them.
   * Orders not on the page are left out; the live signal that follows
   * decides whether they belong to it.
   */
  function patchRows(orders: ProductionOrderResponse[]): void {
    const byId = new Map(orders.map((order) => [order.id, order]))
    if (!items.value.some((order) => byId.has(order.id))) return
    items.value = items.value.map((order) => byId.get(order.id) ?? order)
  }

  /** Reloads the given lots, after they changed. */
  async function refreshLots(ids: Iterable<number>): Promise<void> {
    mergeLots(await fetchLots(ids))
  }

  function triggerRefresh(): void {
    refreshTrigger.value++
  }

  return {
    loading,
    error,
    items,
    total,
    lotsById,
    refreshTrigger,
    refresh,
    fetchRows,
    patchRows,
    refreshLots,
    refreshQuietly,
    triggerRefresh,
  }
})
