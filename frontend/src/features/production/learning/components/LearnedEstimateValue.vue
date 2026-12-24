<script setup lang="ts">
// A learned estimate next to the estimate it corrects: the learned minutes
// and a reason naming the source, its factor, the samples and how far the
// learning reached. With too few samples it says so instead.
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import { useLocaleFormat } from '@/core/i18n/composables/useLocaleFormat'
import { formatDecimal } from '@/core/utils/numbers'
import { formatMinutesDuration } from '../../utils/lotStepDisplay'

import type { LearnedEstimate } from '../types/learnedEstimates'

const props = defineProps<{
  estimate: LearnedEstimate
  // Per piece rather than for a quantity, as on a made item's processes.
  perPiece?: boolean
}>()

const { t } = useI18n()
const { formatNumber } = useLocaleFormat()
// A factor always shows two decimals.
const FACTOR_FORMAT: Intl.NumberFormatOptions = { minimumFractionDigits: 2, maximumFractionDigits: 2 }

const learned = computed(() => props.estimate.level !== 'anchor')

const minutes = computed(() => {
  const value = props.estimate.learned_minutes
  if (value === null) return ''
  return props.perPiece ? `${formatDecimal(value)} min` : formatMinutesDuration(value)
})

// The source NONE learns plain minutes per piece, so its factor is no ratio.
const factor = computed(() =>
  props.estimate.source === 'none'
    ? t('production.learning.perPiece', { minutes: formatDecimal(props.estimate.factor) })
    : `× ${formatNumber(props.estimate.factor, FACTOR_FORMAT)}`,
)

const reason = computed(() =>
  [
    `${t(`production.learning.sources.${props.estimate.source}`)} ${factor.value}`,
    t('production.learning.samples', { count: props.estimate.samples }, props.estimate.samples),
    t(`production.learning.levels.${props.estimate.level}`),
  ].join(' · '),
)
</script>

<template>
  <span class="learned-estimate" data-testid="learned-estimate">
    <template v-if="learned">
      <span class="learned-minutes">{{ minutes }}</span>
      <span class="learned-reason">{{ reason }}</span>
    </template>
    <span v-else class="learned-reason">{{ t('production.learning.notEnough') }}</span>
  </span>
</template>

<style scoped lang="scss">
.learned-estimate {
  display: inline-flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: var(--space-2);
}

.learned-minutes {
  font-weight: 500;
}

.learned-reason {
  font-size: var(--font-size-sm);
  color: var(--p-text-muted-color);
}
</style>
