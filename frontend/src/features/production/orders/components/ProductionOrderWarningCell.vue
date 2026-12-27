<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import { getEmptyPlaceholder } from '@/core/utils/emptyValue'

import type { OrderCellWarning } from '../utils/productionOrderCellWarnings'

// A cell value with the scheduling warnings that concern it, styled like
// the planned date of the lots list: the value turns orange and its
// tooltip names the warnings. A cell without a value names its warnings
// instead, and a cell of tags lists them below the tags.
const props = withDefaults(
  defineProps<{
    warnings: OrderCellWarning[]
    empty?: boolean
    lines?: boolean
  }>(),
  { empty: false, lines: false },
)

const { t } = useI18n()

const severityClass = computed(() => (props.warnings.length === 0 ? undefined : 'cell-warning--warn'))

const tooltip = computed(() =>
  props.warnings.length === 0
    ? undefined
    : props.warnings.map((w) => `${t(w.labelKey)}: ${t(w.tooltipKey)}`).join('\n'),
)

const showLines = computed(() => props.lines || props.empty)
</script>

<template>
  <div class="warning-cell">
    <span
      v-if="!empty"
      :class="showLines ? undefined : severityClass"
      v-tooltip.top="showLines ? undefined : tooltip"
      data-testid="order-cell-value"
    >
      <slot />
    </span>
    <template v-if="showLines">
      <span
        v-for="warning in warnings"
        :key="warning.key"
        class="warning-line cell-warning--warn"
        v-tooltip.top="t(warning.tooltipKey)"
        data-testid="order-cell-warning"
        >{{ t(warning.labelKey) }}</span
      >
    </template>
    <span v-if="empty && warnings.length === 0" class="text-muted">{{
      getEmptyPlaceholder()
    }}</span>
  </div>
</template>

<style scoped lang="scss">
.warning-cell {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--space-1);
}

.warning-line {
  font-size: var(--font-size-xs);
}

.cell-warning--warn {
  color: var(--p-orange-500);
}
</style>
