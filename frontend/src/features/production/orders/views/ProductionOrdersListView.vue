<script setup lang="ts">
import { computed, nextTick, onScopeDispose, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { storeToRefs } from 'pinia'

import { useServerTable } from '@/core/composables/useServerTable'
import { watchLoadingBar } from '@/core/composables/useLoadingBar'
import { useLiveRows } from '@/core/realtime/useLiveRows'
import { LiveResource } from '@/core/realtime/resources'
import PageLayout from '@/shared/components/resource-view/PageLayout.vue'
import DeferredTable from '@/shared/components/resource-view/DeferredTable.vue'
import OrderActionsHost from '../components/OrderActionsHost.vue'
import ProductionOrdersTable from '../components/ProductionOrdersTable.vue'
import ProductionOrdersViews from '../components/ProductionOrdersViews.vue'
import { useProductionOrdersFiltersStore } from '../stores/productionOrdersFiltersStore'
import { useProductionOrdersListStore } from '../stores/productionOrdersListStore'
import { useLiveOrderLots } from '../composables/useLiveOrderLots'
import { useProductionQueueStore } from '../../stores/productionQueueStore'
import {
  buildProductionOrderFilterParams,
  buildProductionOrderListParams,
} from '../utils/productionOrderListParams'

import type { ProductionOrderResponse } from '../../types/productionOrdersResponse'

const route = useRoute()
const router = useRouter()
const listStore = useProductionOrdersListStore()
const filtersStore = useProductionOrdersFiltersStore()
const { items, total, lotsById, loading } = storeToRefs(listStore)
watchLoadingBar(loading)

// The former QA tab, /production/qa, redirects here with `inspections` in
// the query, which switches Inspections Only on before the first fetch.
if (route.query.inspections !== undefined) {
  filtersStore.inspectionsOnly = true
  void router.replace({ query: {} })
}

function pageParams({ first, rows }: { first: number; rows: number }) {
  return buildProductionOrderListParams(filtersStore, { skip: first, limit: rows })
}
const { first, rows, fetchItems, resetAndFetch, resetAndFetchDebounced, onPage } = useServerTable({
  fetchParams: pageParams,
  fetch: (params) => listStore.refresh(params),
})

// Clear resets the typed filters too, whose own watcher would send the same
// request a second time.
let clearing = false
watch(
  () => filtersStore.clearTrigger,
  () => {
    clearing = true
    void nextTick(() => (clearing = false))
  },
)

// Pickers, toggles, the grouping and the sort refetch at once and from the
// first page, so a narrower filter never strands the table on an empty page.
watch(
  () => [
    filtersStore.showCompleted,
    filtersStore.showCanceled,
    filtersStore.lateDelivery,
    filtersStore.lateCommitted,
    filtersStore.hideNotReady,
    filtersStore.inspectionsOnly,
    filtersStore.statuses,
    filtersStore.priorities,
    filtersStore.machineIds,
    filtersStore.machinePoolIds,
    filtersStore.plannedStartFrom,
    filtersStore.plannedStartTo,
    filtersStore.plannedEndFrom,
    filtersStore.plannedEndTo,
    filtersStore.readyStates,
    filtersStore.fabricationMethodIds,
    filtersStore.inspectionMethodIds,
    filtersStore.groupBy,
    filtersStore.sortBy,
    filtersStore.sortDir,
    filtersStore.clearTrigger,
  ],
  resetAndFetch,
)

// Typed filters and number ranges debounce, so a fetch does not fire on
// every keystroke.
watch(
  () => [
    filtersStore.search,
    filtersStore.orderNumber,
    filtersStore.lotNumber,
    filtersStore.projectNumber,
    filtersStore.customer,
    filtersStore.itemPartNumber,
    filtersStore.itemArticleName,
    filtersStore.material,
    filtersStore.sourceDimension,
    filtersStore.sourceType,
    filtersStore.note,
    filtersStore.quantityMin,
    filtersStore.quantityMax,
    filtersStore.estimatedMinutesMin,
    filtersStore.estimatedMinutesMax,
  ],
  () => {
    if (!clearing) resetAndFetchDebounced()
  },
)

watch(() => listStore.refreshTrigger, fetchItems)

// A changed order is refetched alone with the list's filters. A schedule
// walk often moves more orders than the server names one by one and sends a
// bulk signal instead, which refetches the rows shown in place rather than
// reloading the page. A new order or one that left the filters reloads the
// page behind the rows shown, without the loading bar. A changed lot is
// reloaded alone when a row shows it.
useLiveRows<ProductionOrderResponse>({
  resource: LiveResource.PRODUCTION_ORDERS,
  items,
  total,
  fetchByIds: (ids) => listStore.fetchRows({ ...buildProductionOrderFilterParams(filtersStore), ids }),
  onFullRefresh: fetchItems,
  onQuietRefresh: () =>
    void listStore.refreshQuietly(pageParams({ first: first.value, rows: rows.value })),
  bulk: 'visible',
})
useLiveOrderLots({
  visibleLotIds: () => items.value.map((order) => order.lot_id),
  refetch: (ids) => listStore.refreshLots(ids),
})
// An action's own answer reaches its row at once, ahead of the live signal.
onScopeDispose(useProductionQueueStore().onOrdersApplied((orders) => listStore.patchRows(orders)))

function openOrder(order: ProductionOrderResponse): void {
  void router.push({ name: 'ProductionOrderDetail', params: { id: order.id } })
}

const empty = computed(() => items.value.length === 0)
</script>

<template>
  <OrderActionsHost v-slot="{ rowActions }" :lots-by-id="lotsById">
    <PageLayout>
      <template #views>
        <ProductionOrdersViews />
      </template>
      <DeferredTable :loading="loading" :empty="empty">
        <ProductionOrdersTable
          :first="first"
          :rows="rows"
          :row-actions="rowActions"
          @page="onPage"
          @open="openOrder"
        />
      </DeferredTable>
    </PageLayout>
  </OrderActionsHost>
</template>
