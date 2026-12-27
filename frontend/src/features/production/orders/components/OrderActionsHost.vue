<script setup lang="ts">
// Every action of a production order and the dialogs they open, for the
// orders list and the order's own page. The default slot gets `rowActions`,
// which answers what one order can do with the handlers bound. Results reach
// the page through the queue store and the live updates.
import { ref, toRef, watch } from 'vue'

import { getProductionOrders } from '../../api/getProductionOrders'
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
import { stepMethodLabel } from '../../utils/lotStepDisplay'

import type { ProductionOrderResponse } from '../../types/productionOrdersResponse'
import type { LotResponse } from '../../types/productionLotsResponse'
import type { ProductionOrderRowActions } from '../composables/useProductionOrderRowMenu'

const props = defineProps<{
  /** The lots behind the orders shown, whose steps decide what is allowed. */
  lotsById: Map<number, LotResponse>
}>()

defineSlots<{
  default(props: {
    rowActions: (order: ProductionOrderResponse) => ProductionOrderRowActions
  }): unknown
}>()

function positionFor(order: ProductionOrderResponse) {
  return props.lotsById.get(order.lot_id)?.positions?.find((p) => p.id === order.lot_position_id)
}

function processMethodLabel(order: ProductionOrderResponse): string | null {
  const steps = positionFor(order)?.steps ?? []
  if (steps.length === 0) return null
  return [...new Set(steps.map((s) => stepMethodLabel(s)))].join(', ')
}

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
} = useQueueCardActions({ lotsById: toRef(props, 'lotsById'), positionFor, processMethodLabel })

function rowActions(order: ProductionOrderResponse): ProductionOrderRowActions {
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
</script>

<template>
  <slot :row-actions="rowActions" />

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
