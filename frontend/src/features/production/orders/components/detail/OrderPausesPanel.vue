<script setup lang="ts">
// Every pause of the order with its time span and cause, the latest first.
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import { formatISODateTime } from '@/core/utils/dates'
import { formatDurationBetween } from '../../../utils/lotStepDisplay'
import { pauseCauseLabelKey } from '../../../utils/pauseCauses'

import type { ProductionOrderResponse } from '../../../types/productionOrdersResponse'

type Interruption = ProductionOrderResponse['interruptions'][number]

const props = defineProps<{ interruptions: Interruption[] }>()

const { t } = useI18n()

const pauses = computed(() =>
  [...props.interruptions].sort((a, b) => b.paused_at.localeCompare(a.paused_at)),
)

function cause(pause: Interruption): string {
  if (pause.reason === 'lot_hold') return t('productionOrders.tags.pausedLotHold')
  if (pause.pause_cause) return t(pauseCauseLabelKey(pause.pause_cause))
  return t('productionOrders.tags.pausedNoCause')
}
</script>

<template>
  <Panel :header="t('productionOrderDetail.pauses.title')">
    <ul class="pauses">
      <li v-for="pause in pauses" :key="pause.paused_at" class="pause">
        <span class="pause-span">
          {{ formatISODateTime(pause.paused_at) }} →
          {{
            pause.resumed_at
              ? formatISODateTime(pause.resumed_at)
              : t('productionOrderDetail.pauses.running')
          }}
        </span>
        <span class="muted">{{ cause(pause) }}</span>
        <span v-if="pause.resumed_at" class="pause-duration">{{
          formatDurationBetween(pause.paused_at, pause.resumed_at)
        }}</span>
      </li>
    </ul>
  </Panel>
</template>

<style scoped lang="scss">
.pauses {
  display: flex;
  flex-direction: column;
  margin: 0;
  padding: 0;
  list-style: none;
  font-size: var(--font-size-sm);
}

.pause {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: var(--space-2);
  padding: var(--space-2) 0;

  & + & {
    border-top: 1px solid var(--p-content-border-color);
  }
}

.pause-span {
  font-weight: 600;
}

.pause-duration {
  margin-left: auto;
}

.muted {
  color: var(--p-text-muted-color);
}
</style>
