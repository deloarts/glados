<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import { getEmptyPlaceholder } from '@/core/utils/emptyValue'
import { isInspectionOrder, isManualOrder } from '../../utils/queueColumnRouting'

import type { ProductionOrderResponse } from '../../types/productionOrdersResponse'
import type { LotPositionResponse } from '../../types/productionLotsResponse'

// Where the order is worked: its machine, its pool while no machine is
// picked yet, or manual or inspection work, as the board's columns place
// it. A MIXED position is also bought in part, so its supplier order line
// shows below.
const props = defineProps<{
  order: ProductionOrderResponse
  position: LotPositionResponse | null
}>()

const { t } = useI18n()

const steps = computed(() => props.position?.steps ?? [])

const otherWork = computed<string | null>(() => {
  if (isInspectionOrder(steps.value)) return t('productionQueue.board.inspection')
  if (isManualOrder(steps.value)) return t('productionQueue.board.manualWork')
  return null
})

const supplierLine = computed(() => {
  const position = props.position
  if (position?.kind !== 'mixed' || !position.order_number) return null
  return position.supplier_name
    ? `${position.order_number} · ${position.supplier_name}`
    : position.order_number
})
</script>

<template>
  <div class="work-cell">
    <RouterLink
      v-if="order.machine_id !== null && order.machine_internal_name"
      class="table-link"
      :to="`/production/machines/${order.machine_id}`"
      @click.stop
      >{{ order.machine_internal_name }}</RouterLink
    >
    <span v-else-if="order.machine_pool_id" class="work-pool">
      {{ order.machine_pool_name }}
      <Tag
        :value="t('productionOrders.work.pool')"
        severity="info"
        icon="mdi mdi-view-grid-outline"
        v-tooltip.top="t('productionQueue.card.poolUnresolvedTooltip')"
      />
    </span>
    <span v-else-if="otherWork">{{ otherWork }}</span>
    <span v-else class="text-muted">{{ getEmptyPlaceholder() }}</span>
    <span v-if="order.machine_id !== null && order.machine_pool_name" class="work-sub">
      {{ t('productionQueue.card.poolTag', { pool: order.machine_pool_name }) }}
    </span>
    <RouterLink
      v-if="supplierLine && position?.order_id"
      class="table-link work-sub"
      :to="{ name: 'OrderDetail', params: { id: position.order_id } }"
      data-testid="order-work-supplier"
      @click.stop
      @keydown.enter.stop
      >{{ supplierLine }}</RouterLink
    >
    <span v-else-if="supplierLine" class="work-sub" data-testid="order-work-supplier">{{
      supplierLine
    }}</span>
  </div>
</template>

<style scoped lang="scss">
.work-cell {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--space-1);
}

.table-link {
  color: inherit;
  text-decoration: none;

  &:hover {
    color: var(--p-primary-color);
    text-decoration: underline;
  }
}

.work-pool {
  display: flex;
  align-items: center;
  gap: var(--space-2);
}

.work-sub {
  font-size: var(--font-size-xs);
  color: var(--p-text-muted-color);
}
</style>
