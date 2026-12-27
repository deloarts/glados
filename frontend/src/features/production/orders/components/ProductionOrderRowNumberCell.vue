<script setup lang="ts">
import { useI18n } from 'vue-i18n'

// The row number of the orders list. A busy row shows a spinner over its
// number, which keeps its place so the column does not change width.
defineProps<{
  number: number
  busy: boolean
}>()

const { t } = useI18n()
</script>

<template>
  <span class="row-number-slot">
    <span :class="{ 'row-number-hidden': busy }">{{ number }}</span>
    <i
      v-if="busy"
      class="mdi mdi-loading mdi-spin row-busy-mark"
      role="status"
      :aria-label="t('productionOrders.columns.busy')"
      data-testid="order-row-busy"
    />
  </span>
</template>

<style scoped lang="scss">
.row-number-slot {
  position: relative;
  display: inline-block;
}

.row-number-hidden {
  visibility: hidden;
}

.row-busy-mark {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--p-primary-color);
}
</style>
