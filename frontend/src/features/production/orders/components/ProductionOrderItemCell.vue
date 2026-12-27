<script setup lang="ts">
import { useMadeItemLabel } from '@/features/made-items'

import type { LotResponse } from '../../types/productionLotsResponse'
import type { ProductionOrderResponse } from '../../types/productionOrdersResponse'

// The part number opens the item's dialog, the article name stands below.
defineProps<{ order: ProductionOrderResponse; lot: LotResponse | null }>()
const emit = defineEmits<{ 'open-item': [madeItemId: number] }>()

const { format } = useMadeItemLabel()
</script>

<template>
  <div class="stacked-cell">
    <span
      class="table-link"
      role="button"
      tabindex="0"
      @click.stop="emit('open-item', order.made_item_id)"
      @keydown.enter.stop="emit('open-item', order.made_item_id)"
      >{{ format(order.made_item_part_number, order.made_item_revision) }}</span
    >
    <span v-if="lot?.made_item_article_name" class="cell-sub">{{ lot.made_item_article_name }}</span>
  </div>
</template>

<style scoped lang="scss">
.stacked-cell {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--space-1);
}

.cell-sub {
  font-size: var(--font-size-xs);
  color: var(--p-text-muted-color);
}

.table-link {
  font-weight: 600;
  cursor: pointer;
  color: inherit;
  width: fit-content;

  &:hover {
    text-decoration: underline;
    color: var(--p-primary-color);
  }
}
</style>
