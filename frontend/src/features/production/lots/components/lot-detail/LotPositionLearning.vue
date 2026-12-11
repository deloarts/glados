<script setup lang="ts">
// The planner's expected complexity of a position and, while learning is
// on, the learned estimate of its run. The complexity is a structure edit:
// without write:lots, or once the lot no longer allows one, the select is
// disabled and says why.
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import { useErrorToast } from '@/core/composables/useErrorToast'
import { HelpButton } from '@/shared/help'
import LearnedEstimateValue from '../../../learning/components/LearnedEstimateValue.vue'
import { useProductionLotDetailStore } from '../../stores/productionLotDetailStore'
import { MANUFACTURING_COMPLEXITIES } from '../../../utils/productionOrderStatus'

import type { LearnedEstimate } from '../../../learning/types/learnedEstimates'
import type { LotPositionResponse } from '../../../types/productionLotsResponse'
import type { ManufacturingComplexity } from '../../../types/productionOrdersResponse'

const props = defineProps<{
  position: LotPositionResponse
  estimate: LearnedEstimate | null
  learningOn: boolean
  // Why the complexity cannot be changed; empty when it can.
  blockedReason: string
}>()

const emit = defineEmits<{
  changed: []
}>()

const { t } = useI18n()
const { withErrorToast } = useErrorToast()
const store = useProductionLotDetailStore()
const saving = ref(false)

const options = computed(() =>
  MANUFACTURING_COMPLEXITIES.map((value) => ({
    value,
    label: t(`productionAssessment.complexity.${value}`),
  })),
)

async function onChange(value: ManufacturingComplexity | null): Promise<void> {
  saving.value = true
  const saved = await withErrorToast(
    async () => {
      await store.setPositionComplexity(props.position.lot_id, props.position.id, value ?? null)
      return true
    },
    { summary: t('production.learning.complexity.saveFailed') },
  )
  saving.value = false
  if (saved) emit('changed')
}
</script>

<template>
  <div class="position-learning">
    <span class="field-label">{{ t('production.learning.complexity.label') }}</span>
    <span v-tooltip.top="blockedReason || undefined" class="complexity-select">
      <Select
        :model-value="position.expected_complexity ?? null"
        :options="options"
        option-label="label"
        option-value="value"
        :placeholder="t('production.learning.complexity.placeholder')"
        :aria-label="t('production.learning.complexity.label')"
        :disabled="!!blockedReason || saving"
        show-clear
        size="small"
        @update:model-value="onChange"
      />
    </span>
    <template v-if="learningOn && estimate">
      <span class="field-label">{{ t('production.learning.label') }}</span>
      <LearnedEstimateValue :estimate="estimate" />
    </template>
    <HelpButton slug="production/learned-estimates" size="small" rounded />
  </div>
</template>

<style scoped lang="scss">
.position-learning {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  align-items: center;
  gap: var(--space-1) var(--space-3);
}

.field-label {
  font-size: var(--font-size-sm);
  color: var(--p-text-muted-color);
}

.complexity-select {
  max-width: 14rem;
}
</style>
