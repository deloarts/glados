<script setup lang="ts">
// The learned estimate of each process group of a made item for one piece,
// the group a lot position takes. Hidden while learning is off.
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { useSequencedFetch } from '@/core/composables/useSequencedFetch'
import { groupMethodLabel, processGroups } from '@/features/made-items'
import LearnedEstimateValue from './LearnedEstimateValue.vue'
import { getMadeItemLearnedEstimates } from '../api/getMadeItemLearnedEstimates'

import type { MadeItemResponse } from '@/features/made-items'
import type { MadeItemLearnedEstimatesResponse } from '../types/learnedEstimates'

const props = defineProps<{
  itemId: number
  processes: MadeItemResponse['processes']
}>()

const { t, locale } = useI18n()
const result = ref<MadeItemLearnedEstimatesResponse | null>(null)
const { run } = useSequencedFetch(getMadeItemLearnedEstimates)

watch(
  () => props.itemId,
  async (id) => {
    result.value = (await run(id)) ?? null
  },
  { immediate: true },
)

const rows = computed(() => {
  if (!result.value || (result.value.mode ?? 'off') === 'off') return []
  const labels = new Map(
    processGroups(props.processes).map((g) => [g.groupIndex, groupMethodLabel(g, locale.value)]),
  )
  return (result.value.groups ?? []).map((g) => ({
    key: g.group_index,
    label: labels.get(g.group_index) ?? '',
    estimate: g.estimate,
  }))
})
</script>

<template>
  <div v-if="rows.length > 0" class="made-item-learning">
    <span class="learning-heading">{{ t('production.learning.perPieceHeading') }}</span>
    <div v-for="row in rows" :key="row.key" class="learning-row">
      <span class="learning-group">{{ row.label }}</span>
      <LearnedEstimateValue :estimate="row.estimate" per-piece />
    </div>
  </div>
</template>

<style scoped lang="scss">
.made-item-learning {
  display: flex;
  flex-direction: column;
  gap: var(--space-1);
  margin-top: var(--space-3);
}

.learning-heading {
  font-size: var(--font-size-sm);
  font-weight: 500;
}

.learning-row {
  display: grid;
  grid-template-columns: minmax(8rem, auto) minmax(0, 1fr);
  align-items: baseline;
  gap: var(--space-3);
}

.learning-group {
  font-size: var(--font-size-sm);
  color: var(--p-text-muted-color);
}
</style>
