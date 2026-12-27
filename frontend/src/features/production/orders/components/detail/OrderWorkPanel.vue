<script setup lang="ts">
/**
 * Where, when and how the order is worked: its machine or pool, planned and
 * real times, the steps of its lot position with their notes, and whatever
 * keeps it from starting right now.
 */
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { useSequencedFetch } from '@/core/composables/useSequencedFetch'
import { formatDateOrDash, formatDateTimeOrDash } from '@/core/utils/dates'
import CommittedDayMark from '../../../components/CommittedDayMark.vue'
import LearnedEstimateValue from '../../../learning/components/LearnedEstimateValue.vue'
import { getOrderLearnedEstimate } from '../../../learning/api/getOrderLearnedEstimate'
import {
  formatDurationBetween,
  formatMinutesDuration,
  sortedSteps,
  stepMethodLabel,
  stepPerPieceMinutes,
} from '../../../utils/lotStepDisplay'
import {
  conflictLabelKey,
  conflictSeverity,
  conflictTooltipKey,
  orderConflicts,
} from '../../../utils/productionOrderConflicts'
import ProductionOrderWorkCell from '../ProductionOrderWorkCell.vue'

import type { LearnedEstimate } from '../../../learning/types/learnedEstimates'
import type { ProductionOrderResponse } from '../../../types/productionOrdersResponse'
import type { LotPositionResponse } from '../../../types/productionLotsResponse'

const props = defineProps<{
  order: ProductionOrderResponse
  position: LotPositionResponse | null
  /** Why a waiting order cannot start, when something blocks it. */
  startBlocked?: string
}>()

const { t } = useI18n()

const steps = computed(() => (props.position ? sortedSteps(props.position) : []))
const conflicts = computed(() => orderConflicts(props.order))
const orderNote = computed(() => props.order.note?.trim() || null)
const isWaiting = computed(
  () => props.order.status === 'queued' || props.order.status === 'paused',
)
const duration = computed(() =>
  props.order.actual_start && props.order.actual_end
    ? formatDurationBetween(props.order.actual_start, props.order.actual_end)
    : null,
)

function stepTimes(step: LotPositionResponse['steps'][number]): string | null {
  const parts: string[] = []
  if (step.estimated_setup_minutes !== null) {
    parts.push(
      t('productionOrderDetail.work.stepSetup', {
        time: formatMinutesDuration(step.estimated_setup_minutes),
      }),
    )
  }
  const perPiece = stepPerPieceMinutes(step)
  if (perPiece !== null) {
    parts.push(
      t('productionOrderDetail.work.stepPerPiece', { time: formatMinutesDuration(perPiece) }),
    )
  }
  return parts.length > 0 ? parts.join(', ') : null
}

// Only a hint, so it stays away while learning is off or the fetch failed.
const learned = ref<LearnedEstimate | null>(null)
const { run: fetchLearned } = useSequencedFetch(getOrderLearnedEstimate)
watch(
  () => props.order.id,
  async (id) => {
    learned.value = null
    const result = await fetchLearned(id)
    if (result && result.mode !== 'off') learned.value = result.estimate ?? null
  },
  { immediate: true },
)
</script>

<template>
  <Panel :header="t('productionOrderDetail.work.title')">
    <div v-if="conflicts.length > 0" class="conflicts">
      <Tag
        v-for="conflict in conflicts"
        :key="conflict"
        :value="t(conflictLabelKey(conflict))"
        :severity="conflictSeverity[conflict]"
        icon="mdi mdi-alert"
        v-tooltip.top="t(conflictTooltipKey(conflict))"
      />
    </div>

    <div class="detail-grid">
      <div class="field">
        <span class="field-label">{{ t('productionOrderDetail.work.machine') }}</span>
        <ProductionOrderWorkCell class="field-value" :order="order" :position="position" />
      </div>
      <div class="field">
        <span class="field-label">{{ t('productionOrderDetail.work.planned') }}</span>
        <span class="field-value"
          >{{ formatDateOrDash(order.planned_start) }} → {{ formatDateOrDash(order.planned_end) }}
          <CommittedDayMark
            v-if="order.committed && order.committed_day && order.planned_start"
            :committed-day="order.committed_day"
            :planned-start="order.planned_start"
          />
        </span>
        <span v-if="order.planned_start" class="field-sub">{{
          order.planned_by?.full_name ?? t('production.lots.plannedDate.autoPlanner')
        }}</span>
      </div>
      <div class="field">
        <span class="field-label">{{ t('productionOrderDetail.work.estimated') }}</span>
        <span class="field-value">{{ formatMinutesDuration(order.estimated_duration_minutes) }}</span>
      </div>
      <div v-if="learned" class="field">
        <span class="field-label">{{ t('production.learning.label') }}</span>
        <span class="field-value"><LearnedEstimateValue :estimate="learned" /></span>
      </div>
      <div v-if="order.actual_start" class="field">
        <span class="field-label">{{ t('productionOrderDetail.work.startedAt') }}</span>
        <span class="field-value">{{ formatDateTimeOrDash(order.actual_start) }}</span>
      </div>
      <div v-if="order.started_operator" class="field">
        <span class="field-label">{{ t('productionOrderDetail.work.startedBy') }}</span>
        <span class="field-value">{{ order.started_operator.full_name }}</span>
      </div>
      <div v-if="order.actual_end" class="field">
        <span class="field-label">{{ t('productionOrderDetail.work.finishedAt') }}</span>
        <span class="field-value">{{ formatDateTimeOrDash(order.actual_end) }}</span>
        <span v-if="duration" class="field-sub">{{ duration }}</span>
      </div>
      <div v-if="order.expected_setup_minutes !== null" class="field">
        <span class="field-label">{{ t('productionOrderDetail.work.setup') }}</span>
        <span class="field-value">{{
          t('productionQueue.expectedSetup.value', { minutes: order.expected_setup_minutes })
        }}</span>
      </div>
      <div v-if="order.not_before" class="field">
        <span class="field-label">{{ t('productionOrderDetail.work.notBefore') }}</span>
        <span class="field-value">{{ formatDateOrDash(order.not_before) }}</span>
      </div>
    </div>

    <div v-if="steps.length > 0" class="text-block">
      <span class="field-label">{{ t('productionOrderDetail.work.steps') }}</span>
      <ol class="steps">
        <li v-for="step in steps" :key="step.id" class="step">
          <span class="step-head">
            <span class="step-method">{{ stepMethodLabel(step) }}</span>
            <span v-if="stepTimes(step)" class="field-sub">{{ stepTimes(step) }}</span>
          </span>
          <p v-if="step.note" class="text-value">{{ step.note }}</p>
        </li>
      </ol>
    </div>

    <div v-if="orderNote" class="text-block">
      <span class="field-label">{{ t('productionOrderDetail.work.note') }}</span>
      <p class="text-value">{{ orderNote }}</p>
    </div>

    <Message
      v-if="isWaiting && startBlocked"
      severity="info"
      :closable="false"
      class="notice"
      data-testid="order-start-blocked"
    >
      {{ startBlocked }}
    </Message>
  </Panel>
</template>

<style scoped lang="scss">
@use './orderDetailFields';

.conflicts {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-1);
  margin-bottom: var(--space-3);
}

.steps {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  margin: 0;
  padding-left: var(--space-5);
  font-size: var(--font-size-sm);
}

.step-head {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: var(--space-2);
}

.step-method {
  font-weight: 600;
}
</style>
