<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import { getEmptyPlaceholder } from '@/core/utils/emptyValue'

import type { ProductionOrderResponse } from '../../types/productionOrdersResponse'
import type { OrderCellWarning } from '../utils/productionOrderCellWarnings'

// Whether a waiting order can start, from the stored readiness: a Ready
// tag, or a quiet Not Ready whose tooltip names what keeps the order from
// starting. A running or finished order has no state, since its status
// already says all there is.
const props = defineProps<{
  order: ProductionOrderResponse
  warnings: OrderCellWarning[]
}>()

const { t } = useI18n()

const waiting = computed(() => props.order.status === 'queued' || props.order.status === 'paused')

const tooltip = computed(() =>
  props.warnings.length === 0
    ? undefined
    : props.warnings.map((w) => `${t(w.labelKey)}: ${t(w.tooltipKey)}`).join('\n'),
)
</script>

<template>
  <template v-if="waiting">
    <Tag
      v-if="order.ready_to_start"
      :value="t('productionOrders.ready.ready')"
      severity="success"
      data-testid="order-row-state"
    />
    <span v-else class="not-ready" v-tooltip.top="tooltip" data-testid="order-row-state">
      <i class="mdi mdi-timer-sand" aria-hidden="true" />
      {{ t('productionOrders.ready.notReady') }}
    </span>
  </template>
  <span v-else class="text-muted">{{ getEmptyPlaceholder() }}</span>
</template>

<style scoped lang="scss">
.not-ready {
  display: inline-flex;
  align-items: center;
  gap: var(--space-1);
  white-space: nowrap;
  color: var(--p-text-muted-color);
  font-size: var(--font-size-sm);
  cursor: help;
}
</style>
