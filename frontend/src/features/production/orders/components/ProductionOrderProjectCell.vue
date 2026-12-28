<script setup lang="ts">
import { getEmptyPlaceholder } from '@/core/utils/emptyValue'

import type { LotResponse } from '../../types/productionLotsResponse'

// The project number links to the project's page, the customer stands below.
defineProps<{ lot: LotResponse | null }>()
</script>

<template>
  <div v-if="lot?.project_number" class="stacked-cell">
    <RouterLink
      class="table-link"
      :to="`/workspace/projects/${lot.project_id}`"
      data-testid="order-row-project"
      @click.stop
      @keydown.enter.stop
      >{{ lot.project_number }}</RouterLink
    >
    <span v-if="lot.project_customer" class="cell-sub">{{ lot.project_customer }}</span>
  </div>
  <span v-else class="text-muted">{{ getEmptyPlaceholder() }}</span>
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
