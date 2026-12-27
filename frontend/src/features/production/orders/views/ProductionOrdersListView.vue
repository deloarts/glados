<script setup lang="ts">
import { computed, nextTick, onScopeDispose, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { storeToRefs } from 'pinia'

import { useServerTable } from '@/core/composables/useServerTable'
import { watchLoadingBar } from '@/core/composables/useLoadingBar'
import { useLiveRows } from '@/core/realtime/useLiveRows'
import { LiveResource } from '@/core/realtime/resources'
import PageLayout from '@/shared/components/resource-view/PageLayout.vue'
import DeferredTable from '@/shared/components/resource-view/DeferredTable.vue'
import { getProductionOrders } from '../../api/getProductionOrders'
import { stepMethodLabel } from '../../utils/lotStepDisplay'
import ProductionOrderCompletionDialog from '../../components/ProductionOrderCompletionDialog.vue'
import ScrapPiecesDialog from '../../components/ScrapPiecesDialog.vue'
import {
  ManufacturingAssessmentDialog,
  ProductionOrderMergeDialog,
  ProductionOrderPauseDialog,
  ProductionOrderSplitDialog,
  ProductionOrderStartDialog,
  useQueueCardActions,
} from '../../queue'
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

const router = useRouter()
const listStore = useProductionOrdersListStore()
const filtersStore = useProductionOrdersFiltersStore()
const { items, total, lotsById, loading } = storeToRefs(listStore)
watchLoadingBar(loading)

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
    filtersStore.lateOnly,
    filtersStore.hideNotReady,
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

function positionFor(order: ProductionOrderResponse) {
  return lotsById.value.get(order.lot_id)?.positions?.find((p) => p.id === order.lot_position_id)
}

function processMethodLabel(order: ProductionOrderResponse): string | null {
  const steps = positionFor(order)?.steps ?? []
  if (steps.length === 0) return null
  return [...new Set(steps.map((s) => stepMethodLabel(s)))].join(', ')
}

// The queue card's actions and dialogs. Their results reach the rows through
// the live updates above.
const {
  splitTarget,
  showSplit,
  mergeTarget,
  showMerge,
  startTarget,
  showStart,
  pauseTarget,
  showPause,
  completionTarget,
  showCompletion,
  completionSteps,
  assessmentTarget,
  showAssessment,
  scrapDialogRef,
  onCompletionRecorded,
  cardBindings,
} = useQueueCardActions({ lotsById, positionFor, processMethodLabel })

function rowActions(order: ProductionOrderResponse) {
  const bindings = cardBindings(order, 'machine', false)
  return {
    order,
    lot: bindings.lot,
    canWrite: bindings.canWrite,
    canManage: bindings.canManage,
    onStart: bindings.onStart,
    onPause: bindings.onPause,
    onSplit: bindings.onSplit,
    onMerge: bindings.onMerge,
    onComplete: bindings.onComplete,
    onCancel: bindings.onCancel,
    onScrap: bindings.onScrap,
    onTogglePin: bindings.onTogglePin,
    onUncommit: bindings.onUncommit,
  }
}

// The orders a merge can take in are the queued siblings on the same
// position, which need not be on the page shown.
const mergeCandidates = ref<ProductionOrderResponse[]>([])
watch(mergeTarget, async (target) => {
  mergeCandidates.value = []
  if (!target) return
  const page = await getProductionOrders({
    lot_position_id: target.lot_position_id,
    statuses: ['queued'],
  }).catch(() => null)
  if (page && mergeTarget.value?.id === target.id) mergeCandidates.value = page.items
})

function openOrder(order: ProductionOrderResponse): void {
  void router.push({ name: 'ProductionOrderDetail', params: { id: order.id } })
}

const empty = computed(() => items.value.length === 0)
</script>

<template>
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

  <ProductionOrderSplitDialog v-model:visible="showSplit" :order="splitTarget" />
  <ProductionOrderMergeDialog v-model:visible="showMerge" :order="mergeTarget" :orders="mergeCandidates" />
  <ProductionOrderStartDialog v-model:visible="showStart" :order="startTarget" />
  <ProductionOrderPauseDialog v-model:visible="showPause" :order="pauseTarget" />
  <ProductionOrderCompletionDialog
    v-model:visible="showCompletion"
    :order="completionTarget"
    :steps="completionSteps"
    @recorded="onCompletionRecorded"
  />
  <ManufacturingAssessmentDialog v-model:visible="showAssessment" :order="assessmentTarget" />
  <ScrapPiecesDialog ref="scrapDialogRef" />
</template>
