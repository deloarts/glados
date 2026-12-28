<script setup lang="ts">
import { computed, useTemplateRef } from 'vue'

import { useLotDetail } from '@/shared/composables/useLotDetail'
import { disabledItemTooltipPt } from '@/shared/utils/menuItemTooltip'
import ExpectedSetupDialog from '../../components/ExpectedSetupDialog.vue'
import { useProductionOrderRowMenu } from '../composables/useProductionOrderRowMenu'

import type ContextMenu from 'openvue/contextmenu'
import type { ProductionOrderResponse } from '../../types/productionOrdersResponse'
import type { ProductionOrderRowActions } from '../composables/useProductionOrderRowMenu'

// The right click menu of an orders row, with every action of the queue card.
const props = defineProps<{
  rowActions: (order: ProductionOrderResponse) => ProductionOrderRowActions
}>()
const order = defineModel<ProductionOrderResponse | null>('order', { required: true })
const emit = defineEmits<{
  open: [order: ProductionOrderResponse]
  'open-item': [madeItemId: number]
}>()

const { openLotDetail } = useLotDetail()
const menu = useTemplateRef<InstanceType<typeof ContextMenu>>('menu')
const { items, expectedSetupOrder } = useProductionOrderRowMenu({
  actions: () => (order.value ? props.rowActions(order.value) : null),
  open: {
    order: (target) => emit('open', target),
    lot: (target) => openLotDetail(target.lot_id),
    item: (target) => emit('open-item', target.made_item_id),
  },
})

const showExpectedSetup = computed({
  get: () => expectedSetupOrder.value !== null,
  set: (visible: boolean) => {
    if (!visible) expectedSetupOrder.value = null
  },
})

defineExpose({ show: (event: Event) => menu.value?.show(event) })
</script>

<template>
  <ContextMenu ref="menu" :model="items" :pt="disabledItemTooltipPt" @hide="order = null" />
  <ExpectedSetupDialog
    v-if="expectedSetupOrder"
    v-model:visible="showExpectedSetup"
    :order="expectedSetupOrder"
  />
</template>
