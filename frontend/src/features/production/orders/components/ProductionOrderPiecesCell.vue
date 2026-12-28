<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import { useLocaleFormat } from '@/core/i18n/composables/useLocaleFormat'
import { orderPieceLosses } from '../utils/productionOrderPieces'

import type { ProductionOrderResponse } from '../../types/productionOrdersResponse'

// The pieces done of the order's quantity, with the lost pieces below in
// orange once there are any, so a quality problem shows in the list without
// opening the order. Each lost piece is named once: as scrapped, as rework,
// or as rejected while neither is recorded.
const props = defineProps<{
  order: ProductionOrderResponse
}>()

const { t } = useI18n()
const { formatNumber } = useLocaleFormat()

const losses = computed(() => {
  const { scrap, rework, undecided } = orderPieceLosses(props.order)
  return [
    scrap > 0 ? t('productionOrders.pieces.scrapped', { n: formatNumber(scrap) }) : null,
    rework > 0 ? t('productionOrders.pieces.rework', { n: formatNumber(rework) }) : null,
    undecided > 0 ? t('productionOrders.pieces.rejected', { n: formatNumber(undecided) }) : null,
  ].filter((line): line is string => line !== null)
})
</script>

<template>
  <div class="pieces-cell">
    <span>{{ formatNumber(order.quantity_completed) }} / {{ formatNumber(order.quantity) }}</span>
    <span v-if="losses.length > 0" class="losses" data-testid="order-row-losses">{{
      losses.join(' · ')
    }}</span>
  </div>
</template>

<style scoped lang="scss">
.pieces-cell {
  display: flex;
  flex-direction: column;
  gap: var(--space-1);
  white-space: nowrap;
}

.losses {
  font-size: var(--font-size-xs);
  color: var(--p-orange-500);
}
</style>
