<script setup lang="ts">
/**
 * What an inspector checks and under which instructions, for an order whose
 * position is an inspection: the method with its description, whether it
 * needs evidence, and what keeps the inspector from recording a result.
 */
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import { getEmptyPlaceholder } from '@/core/utils/emptyValue'
import { useLocalizedText } from '@/shared/composables/useLocalizedText'
import { localizeLabel } from '@/shared/utils/localizeLabel'

import type { LotStepResponse } from '../../../types/productionLotsResponse'
import type { InspectionMethodResponse } from '@/features/inspection-methods'

const props = defineProps<{
  step: LotStepResponse
  /** null while the method list loads, or for a method it does not hold. */
  method: InspectionMethodResponse | null
  canRecord: boolean
  evidenceBlocking: boolean
}>()

const { t } = useI18n()
const { localize } = useLocalizedText()

const instructions = computed(() => localize(props.method?.description).trim() || null)
</script>

<template>
  <Panel :header="t('productionOrderDetail.inspection.title')">
    <div class="detail-grid">
      <div class="field">
        <span class="field-label">{{ t('productionOrderDetail.inspection.method') }}</span>
        <span class="field-value">{{
          localizeLabel(step.inspection_method_name) || getEmptyPlaceholder()
        }}</span>
      </div>
      <div class="field">
        <span class="field-label">{{ t('productionOrderDetail.inspection.evidenceRequired') }}</span>
        <span class="field-value">{{
          step.inspection_method_requires_evidence ? t('common.yes') : t('common.no')
        }}</span>
      </div>
    </div>

    <div v-if="instructions" class="text-block">
      <span class="field-label">{{ t('productionOrderDetail.inspection.instructions') }}</span>
      <p class="text-value">{{ instructions }}</p>
    </div>

    <!-- What stops an inspector finishing, stated up front rather than
         discovered at submit. -->
    <Message v-if="!canRecord" severity="secondary" :closable="false" class="notice">
      {{ t('productionOrderDetail.recordPermissionTooltip') }}
    </Message>
    <Message v-else-if="evidenceBlocking" severity="warn" :closable="false" class="notice">
      {{ t('productionOrderDetail.inspection.evidenceBlocking') }}
    </Message>
  </Panel>
</template>

<style scoped lang="scss">
@use './orderDetailFields';
</style>
