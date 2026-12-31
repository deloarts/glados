<script setup lang="ts">
// The calendar mark of a committed order: the day the floor was told, red
// once the server says the order will not start on that day.
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import { formatISODate } from '@/core/utils/dates'

const props = defineProps<{
  committedDay: string
  late: boolean
}>()

const { t } = useI18n()

const tooltip = computed(() => {
  const date = formatISODate(props.committedDay)
  return props.late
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
