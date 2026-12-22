<script setup lang="ts">
// The calendar mark of a committed order: the day the floor was told, red
// once the forecast start has moved past that day.
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import { formatISODate } from '@/core/utils/dates'
import { isPastCommittedDay } from '../planning/utils/planningBoardLanes'

const props = defineProps<{
  committedDay: string
  plannedStart: string | null
}>()

const { t } = useI18n()

const late = computed(() =>
  isPastCommittedDay({ committed_day: props.committedDay, planned_start: props.plannedStart }),
)
const tooltip = computed(() => {
  const date = formatISODate(props.committedDay)
  return late.value
    ? t('productionQueue.card.committedLate', { date })
    : t('productionQueue.card.committed', { date })
})
</script>

<template>
  <i
    v-tooltip.top="tooltip"
    class="mdi committed-mark"
    :class="late ? 'mdi-calendar-alert committed-mark--late' : 'mdi-calendar-check'"
    :aria-label="tooltip"
  />
</template>

<style scoped lang="scss">
.committed-mark {
  color: var(--p-primary-color);
}

.committed-mark--late {
  color: var(--p-red-500);
}
</style>
