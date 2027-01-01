<script setup lang="ts">
import { useI18n } from 'vue-i18n'

import { productionOrderStatusSeverity } from '../../utils/productionOrderStatus'
import { useDeliveryLateTooltip } from '../../composables/useDeliveryLateTooltip'
import { useOrderPauseTooltip } from '../composables/useOrderPauseTooltip'

import type { ProductionOrderResponse } from '../../types/productionOrdersResponse'

// The status of an order, as on the queue card, plus Delivery Late while
// its lot will miss the target date. A paused order names since when and why in the tag's
// tooltip. The card's other warnings sit in the list's cells they concern,
// see productionOrderCellWarnings.
const props = defineProps<{
  order: ProductionOrderResponse
}>()

const { t } = useI18n()

const pauseTooltip = useOrderPauseTooltip(() => props.order)
const deliveryLateTooltip = useDeliveryLateTooltip(() => props.order)
</script>

<template>
  <div class="tags-cell">
    <Tag
      :value="t(`productionQueue.status.${order.status}`)"
      :severity="productionOrderStatusSeverity[order.status]"
      v-tooltip.top="pauseTooltip"
      data-testid="order-row-status"
    />
    <Tag
      v-if="deliveryLateTooltip"
      :value="t('productionOrders.tags.deliveryLate')"
      severity="danger"
      icon="mdi mdi-clock-alert-outline"
      v-tooltip.top="deliveryLateTooltip"
      data-testid="order-row-delivery-late"
    />
  </div>
</template>

<style scoped lang="scss">
.tags-cell {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-1);
  max-width: 22rem;
}
</style>
