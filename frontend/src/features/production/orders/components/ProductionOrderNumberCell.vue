<script setup lang="ts">
import { useI18n } from 'vue-i18n'

import { useLotDetail } from '@/shared/composables/useLotDetail'

import type { ProductionOrderResponse } from '../../types/productionOrdersResponse'

// The order number, with the lot and its position below it in the small
// font of the item's article name. The lot opens its dialog, and a pin
// marks an order pinned to its place in the queue.
defineProps<{
  order: ProductionOrderResponse
}>()

const { t } = useI18n()
const { openLotDetail } = useLotDetail()
</script>

<template>
  <div class="number-cell">
    <span class="order-number">
      {{ order.production_order_number }}
      <i
        v-if="order.pinned"
        class="mdi mdi-pin pinned-mark"
        v-tooltip.top="t('productionOrders.columns.pinned')"
        :aria-label="t('productionOrders.columns.pinned')"
        data-testid="order-row-pinned"
      />
    </span>
    <span class="lot-line">
      <a
        class="lot-link"
        role="button"
        tabindex="0"
        data-testid="order-row-lot"
        @click.stop="openLotDetail(order.lot_id)"
        @keydown.enter.stop="openLotDetail(order.lot_id)"
        >{{ order.lot_number }}</a
      >
      <span v-if="order.lot_position_count > 1" class="position">
        {{
          t('productionOrders.columns.position', {
            sequence: order.lot_position_sequence,
            count: order.lot_position_count,
          })
        }}
      </span>
    </span>
  </div>
</template>

<style scoped lang="scss">
.number-cell {
  display: flex;
  flex-direction: column;
  gap: var(--space-1);
}

.order-number {
  font-weight: 600;
  white-space: nowrap;
}

.pinned-mark {
  color: var(--p-orange-500);
  font-size: var(--font-size-sm);
}

.lot-line {
  display: inline-flex;
  align-items: baseline;
  gap: var(--space-2);
  white-space: nowrap;
  font-size: var(--font-size-xs);
}

.lot-link {
  cursor: pointer;
  color: inherit;

  &:hover {
    text-decoration: underline;
    color: var(--p-primary-color);
  }
}

.position {
  color: var(--p-text-muted-color);
}
</style>
