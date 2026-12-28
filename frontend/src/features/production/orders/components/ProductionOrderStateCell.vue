<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import { getEmptyPlaceholder } from '@/core/utils/emptyValue'

import { useOrderPauseTooltip } from '../composables/useOrderPauseTooltip'

import type { ProductionOrderResponse } from '../../types/productionOrdersResponse'
import type { OrderCellWarning } from '../utils/productionOrderCellWarnings'

// Where an open order stands. A queued order shows the stored readiness: a
// Ready tag, or a quiet Not Ready whose tooltip names what keeps the order
// from starting. A running order shows Running and a paused one Paused with
// its cause, since both started already and readiness says nothing about
// them. A finished order has no state.
const props = defineProps<{
  order: ProductionOrderResponse
  warnings: OrderCellWarning[]
}>()

const { t } = useI18n()

const pauseTooltip = useOrderPauseTooltip(() => props.order)

const tooltip = computed(() =>
  props.warnings.length === 0
    ? undefined
    : props.warnings.map((w) => `${t(w.labelKey)}: ${t(w.tooltipKey)}`).join('\n'),
)
</script>

<template>
  <template v-if="order.status === 'queued'">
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
  <Tag
    v-else-if="order.status === 'in_progress'"
    :value="t('productionOrders.ready.running')"
    severity="info"
    data-testid="order-row-state"
  />
  <Tag
    v-else-if="order.status === 'paused'"
    :value="t('productionOrders.ready.paused')"
    severity="warn"
    v-tooltip.top="pauseTooltip"
    data-testid="order-row-state"
  />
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
