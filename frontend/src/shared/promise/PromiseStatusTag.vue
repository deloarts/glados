<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import { formatISODate } from '@/core/utils/dates'
import { getEmptyPlaceholder } from '@/core/utils/emptyValue'

import type { LotPromiseResponse, ProjectPromiseResponse } from './promiseTypes'
import { promiseBasisKey, promiseStatusIcon, promiseStatusSeverity } from './promiseStatus'

// The buffer status of a lot's or a project's promise as a coloured tag. The
// tooltip says what set the forecast, the forecast finish against the target
// date, whether it rests on estimates or an assumed material date, and a
// colour that is still waiting for its hold time.
const props = defineProps<{ promise: LotPromiseResponse | ProjectPromiseResponse | null | undefined }>()

const { t } = useI18n()

function day(value: string | null | undefined): string {
  return value ? formatISODate(value) : getEmptyPlaceholder()
}

const tooltip = computed(() => {
  const promise = props.promise
  if (!promise) return ''
  const lines = [
    t(`production.promise.reason.${promise.reason}`),
    t('production.promise.tooltip.dates', {
      finish: day(promise.forecast_finish),
      target: day(promise.target_date),
    }),
  ]
  const basis = promiseBasisKey(promise)
  if (basis) lines.push(t(basis))
  if (promise.pending_status) {
    lines.push(t('production.promise.tooltip.pending', { status: t(`production.promise.status.${promise.pending_status}`) }))
  }
  if (promise.frozen) lines.push(t('production.promise.tooltip.frozen'))
  return lines.join('\n')
})
</script>

<template>
  <Tag
    v-if="promise"
    v-tooltip.top="tooltip"
    class="promise-status-tag"
    :value="t(`production.promise.status.${promise.status}`)"
    :severity="promiseStatusSeverity[promise.status]"
    :icon="promiseStatusIcon[promise.status]"
    :aria-label="`${t('production.promise.label')}: ${t(`production.promise.status.${promise.status}`)}. ${tooltip}`"
  />
  <span v-else class="promise-status-empty">{{ getEmptyPlaceholder() }}</span>
</template>

<style scoped>
.promise-status-tag {
  white-space: nowrap;
}
</style>
