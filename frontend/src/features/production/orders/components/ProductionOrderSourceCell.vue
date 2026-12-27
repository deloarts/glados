<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import { formatISODate } from '@/core/utils/dates'
import { getEmptyPlaceholder } from '@/core/utils/emptyValue'
import { useSourceMaterialCache } from '../../queue'

import type { ProductionOrderResponse } from '../../types/productionOrdersResponse'
import type { LotResponse } from '../../types/productionLotsResponse'

// The order's source material as the queue card shows it: the lot's source,
// its manufacturer, the state of its purchase order and a warning when the
// stock item's material differs from the part's.
const props = defineProps<{
  order: ProductionOrderResponse
  lot: LotResponse | null
}>()

const { t } = useI18n()
const { resolve: resolveSourceItem } = useSourceMaterialCache()

// Only resolvable when sourced from stock; cached across rows.
const sourceItem = computed(() => resolveSourceItem(props.lot?.source_item_id ?? null))

const materialMismatch = computed(() => {
  const expected = props.order.made_item_material
  const actual = sourceItem.value?.material
  if (!expected || !actual) return false
  return expected.trim().toLowerCase() !== actual.trim().toLowerCase()
})

const orderState = computed(() => {
  const lot = props.lot
  if (!lot || !lot.source_order_id) return null
  if (lot.source_delivery_date) {
    return t('productionQueue.card.sourceDelivered', {
      date: formatISODate(lot.source_delivery_date),
    })
  }
  if (lot.source_expected_delivery_date) {
    return t('productionQueue.card.sourceExpected', {
      date: formatISODate(lot.source_expected_delivery_date),
    })
  }
  return t('productionQueue.card.sourceOrdered', { number: lot.source_order_number })
})
</script>

<template>
  <div class="source-cell">
    <span>{{ lot?.source_label || order.made_item_base_size || getEmptyPlaceholder() }}</span>
    <span v-if="lot?.source_sublabel" class="source-sub">{{ lot.source_sublabel }}</span>
    <span v-if="sourceItem?.manufacturer_name" class="source-sub">{{
      sourceItem.manufacturer_name
    }}</span>
    <span v-if="orderState" class="source-sub">{{ orderState }}</span>
    <Tag
      v-if="materialMismatch"
      :value="t('productionQueue.card.materialMismatch')"
      severity="warn"
      icon="mdi mdi-alert"
      v-tooltip.top="
        t('productionQueue.card.materialMismatchTooltip', {
          expected: order.made_item_material,
          actual: sourceItem?.material,
        })
      "
    />
  </div>
</template>

<style scoped lang="scss">
.source-cell {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--space-1);
}

.source-sub {
  font-size: var(--font-size-xs);
  color: var(--p-text-muted-color);
}
</style>
