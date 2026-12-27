<script setup lang="ts">
// The measured times and the complexity a worker entered after the order.
import { useI18n } from 'vue-i18n'

import { formatISODateTime } from '@/core/utils/dates'
import { getEmptyPlaceholder } from '@/core/utils/emptyValue'
import { formatDecimalMinutes } from '../../../lots/utils/timeComparison'

import type { ManufacturingAssessmentResponse } from '../../../types/productionOrdersResponse'

defineProps<{ assessment: ManufacturingAssessmentResponse }>()

const { t } = useI18n()
</script>

<template>
  <Panel :header="t('production.lots.detail.record.execution.assessment')">
    <div class="detail-grid">
      <div class="field">
        <span class="field-label">{{
          t('production.lots.detail.record.execution.actualPerPiece')
        }}</span>
        <span class="field-value"
          >{{ formatDecimalMinutes(assessment.actual_minutes_per_piece) }} min</span
        >
      </div>
      <div v-if="assessment.actual_setup_minutes !== null" class="field">
        <span class="field-label">{{
          t('production.lots.detail.record.execution.actualSetup')
        }}</span>
        <span class="field-value"
          >{{ formatDecimalMinutes(assessment.actual_setup_minutes) }} min</span
        >
      </div>
      <div class="field">
        <span class="field-label">{{
          t('production.lots.detail.record.execution.complexity')
        }}</span>
        <span class="field-value">{{
          t(`productionAssessment.complexity.${assessment.complexity}`)
        }}</span>
      </div>
      <div class="field">
        <span class="field-label">{{
          t('production.lots.detail.record.execution.assessedBy')
        }}</span>
        <span class="field-value">{{
          assessment.operator?.full_name ?? getEmptyPlaceholder()
        }}</span>
        <span class="field-sub">{{ formatISODateTime(assessment.created) }}</span>
      </div>
    </div>
    <div v-if="assessment.note" class="text-block">
      <span class="field-label">{{ t('production.lots.detail.record.execution.note') }}</span>
      <p class="text-value">{{ assessment.note }}</p>
    </div>
  </Panel>
</template>

<style scoped lang="scss">
@use './orderDetailFields';
</style>
