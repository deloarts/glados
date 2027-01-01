<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { HelpButton } from '@/shared/help'
import { formatDateOrDash, formatISODate, formatISODateTime } from '@/core/utils/dates'
import {
  conflictLabelKey,
  conflictSeverity,
  conflictTooltipKey,
} from '../../utils/productionOrderConflicts'
import { formatDecimal, formatQuantity } from '@/core/utils/numbers'
import { formatDecimalMinutes } from '../utils/timeComparison'
import { formatMinutesDuration } from '../../utils/lotStepDisplay'
import {
  productionOrderPrioritySeverity,
  productionOrderStatusSeverity,
} from '../../utils/productionOrderStatus'
import LotRecordMeta from './lot-detail/LotRecordMeta.vue'
import ExpectedSetupDialog from '../../components/ExpectedSetupDialog.vue'
import { usePermissions } from '@/core/composables/usePermissions'
import { Permission } from '@/core/auth/permissions'
import { useMissingPermission } from '@/shared/composables/useMissingPermission'
import { getEmptyPlaceholder } from '@/core/utils/emptyValue'
import { useMadeItemLabel } from '@/features/made-items'
import { useSequencedFetch } from '@/core/composables/useSequencedFetch'
import LearnedEstimateValue from '../../learning/components/LearnedEstimateValue.vue'
import { getOrderLearnedEstimate } from '../../learning/api/getOrderLearnedEstimate'

import type { LearnedEstimate } from '../../learning/types/learnedEstimates'

import type {
  ManufacturingAssessmentResponse,
  ProductionOrderResponse,
} from '../../types/productionOrdersResponse'

const props = defineProps<{
  order: ProductionOrderResponse | null
  startedBy: string | null
  endedBy: string | null
  duration: string | null
  assessment: ManufacturingAssessmentResponse | null
}>()

const visible = defineModel<boolean>('visible', { default: false })

const { t } = useI18n()
const { format: madeItemLabel } = useMadeItemLabel()
const { hasPermission } = usePermissions()
const { missing } = useMissingPermission()

// The order as the expected setup last saved it here, so the field and a
// second save see the new value before the opener reads the order again.
const saved = ref<ProductionOrderResponse | null>(null)
const setupOrder = computed(() =>
  saved.value && saved.value.id === props.order?.id ? saved.value : props.order,
)
const showExpectedSetup = ref(false)
// Updating the order needs write:production_orders, a pinned one
// manage:production_orders.
const expectedSetupBlocked = computed(() => {
  if (!props.order) return ''
  const needed = props.order.pinned
    ? Permission.MANAGE_PRODUCTION_ORDERS
    : Permission.WRITE_PRODUCTION_ORDERS
  return hasPermission(needed) ? '' : missing(needed)
})

// The learned estimate, fetched when the dialog opens; null while learning
// is off or the fetch failed, since it is only a hint.
const learned = ref<LearnedEstimate | null>(null)
const { run: fetchLearned } = useSequencedFetch(getOrderLearnedEstimate)
watch(
  () => [visible.value, props.order?.id] as const,
  async ([open, orderId]) => {
    learned.value = null
    if (!open || !orderId) return
    const result = await fetchLearned(orderId)
    learned.value = result && result.mode !== 'off' ? (result.estimate ?? null) : null
  },
  { immediate: true },
)
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    :style="{ width: 'var(--dialog-width-md)' }"
  >
    <template #header>
      <div class="po-detail-dialog-header">
        <span class="p-dialog-title">{{ order?.production_order_number ?? '' }}</span>
        <span class="po-detail-dialog-help">
          <HelpButton slug="production/production-order-lifecycle" anchor="statuses" icon="mdi mdi-help" rounded />
        </span>
      </div>
    </template>
    <div v-if="order" class="po-detail">
      <div class="po-detail-tags">
        <Tag
          :value="t(`production.lots.orderStatus.${order.status}`)"
          :severity="productionOrderStatusSeverity[order.status]"
        />
        <Tag
          :value="t(`productionQueue.priority.${order.priority}`)"
          :severity="productionOrderPrioritySeverity[order.priority]"
        />
        <Tag
          v-for="conflict in order.conflicts"
          :key="conflict"
          :value="t(conflictLabelKey(conflict))"
          :severity="conflictSeverity[conflict]"
          icon="mdi mdi-alert"
          v-tooltip.top="t(conflictTooltipKey(conflict))"
        />
      </div>

      <div class="detail-grid">
        <div class="field">
          <span class="field-label">{{
            t('production.lots.detail.record.execution.orderDialog.lot')
          }}</span>
          <span class="field-value">{{ order.lot_number }}</span>
        </div>
        <div class="field">
          <span class="field-label">{{
            t('production.lots.detail.record.execution.orderDialog.item')
          }}</span>
          <span class="field-value">{{
            madeItemLabel(order.made_item_part_number, order.made_item_revision)
          }}</span>
        </div>
        <div class="field">
          <span class="field-label">{{
            t('production.lots.detail.record.execution.orderDialog.position')
          }}</span>
          <span class="field-value">
            {{
              t('production.lots.detail.record.execution.orderDialog.positionValue', {
                sequence: order.lot_position_sequence,
                count: order.lot_position_count,
              })
            }}
          </span>
        </div>
        <div class="field">
          <span class="field-label">{{ t('production.lots.detail.record.execution.qty') }}</span>
          <span class="field-value"
            >{{ formatQuantity(order.quantity_completed) }} /
            {{ formatQuantity(order.quantity) }}</span
          >
        </div>
        <div v-if="order.machine_pool_name" class="field">
          <span class="field-label">{{ t('production.lots.detail.record.execution.pool') }}</span>
          <span class="field-value">{{ order.machine_pool_name }}</span>
        </div>
        <div v-if="order.machine_internal_name" class="field">
          <span class="field-label">{{
            t('production.lots.detail.record.execution.machine')
          }}</span>
          <span class="field-value">{{ order.machine_internal_name }}</span>
        </div>
        <div class="field field-wide">
          <span class="field-label">{{
            t('production.lots.detail.record.execution.planned')
          }}</span>
          <span class="field-value">
            {{ formatDateOrDash(order.planned_start) }} → {{ formatDateOrDash(order.planned_end) }} ({{
              order.planned_by?.full_name ?? t('production.lots.plannedDate.autoPlanner')
            }})
          </span>
        </div>
        <div v-if="order.actual_start" class="field field-wide">
          <span class="field-label">{{ t('production.lots.detail.record.execution.actual') }}</span>
          <span class="field-value">
            {{ formatDateOrDash(order.actual_start) }} → {{ formatDateOrDash(order.actual_end) }}
          </span>
        </div>
        <div v-if="startedBy" class="field">
          <span class="field-label">{{
            t('production.lots.detail.record.execution.startedBy')
          }}</span>
          <span class="field-value">{{ startedBy }}</span>
        </div>
        <div v-if="endedBy" class="field">
          <span class="field-label">{{
            t('production.lots.detail.record.execution.endedBy')
          }}</span>
          <span class="field-value">{{ endedBy }}</span>
        </div>
        <div v-if="duration" class="field">
          <span class="field-label">{{
            t('production.lots.detail.record.execution.duration')
          }}</span>
          <span class="field-value">{{ duration }}</span>
        </div>
        <div class="field">
          <span class="field-label">{{
            t('production.lots.detail.record.execution.estimated')
          }}</span>
          <span class="field-value">{{
            formatMinutesDuration(order.estimated_duration_minutes)
          }}</span>
        </div>
        <div v-if="learned" class="field">
          <span class="field-label">{{ t('production.learning.label') }}</span>
          <span class="field-value"><LearnedEstimateValue :estimate="learned" /></span>
        </div>
        <div v-if="order.pinned || (order.committed && order.committed_day)" class="field">
          <span class="field-label">{{
            t('production.lots.detail.record.execution.scheduling')
          }}</span>
          <span class="field-value">
            <template v-if="order.pinned">
              {{ t('production.lots.detail.record.execution.pinned') }}
            </template>
            <template v-if="order.committed && order.committed_day">
              <template v-if="order.pinned">·</template>
              {{
                t('production.lots.detail.record.execution.committed', {
                  date: formatISODate(order.committed_day),
                })
              }}
            </template>
          </span>
        </div>
        <div v-if="setupOrder?.expected_setup_minutes != null" class="field">
          <span class="field-label">{{ t('productionQueue.expectedSetup.field') }}</span>
          <span class="field-value" data-testid="order-expected-setup">{{
            t('productionQueue.expectedSetup.value', { minutes: setupOrder.expected_setup_minutes })
          }}</span>
        </div>
        <div v-if="order.not_before" class="field">
          <span class="field-label">{{
            t('production.lots.detail.record.execution.notBefore')
          }}</span>
          <span class="field-value">{{ formatDateOrDash(order.not_before) }}</span>
        </div>
        <div v-if="order.waiting_on_raw_material" class="field">
          <span class="field-label">{{
            t('production.lots.detail.record.execution.orderDialog.blocked')
          }}</span>
          <Tag
            :value="t('productionQueue.card.waitingOnRawMaterial')"
            severity="warn"
            icon="mdi mdi-alert"
            v-tooltip.top="t('productionQueue.card.waitingOnRawMaterialTooltip')"
          />
        </div>
        <div v-if="order.note" class="field field-wide">
          <span class="field-label">{{ t('production.lots.detail.record.execution.note') }}</span>
          <span class="field-value field-note">{{ order.note }}</span>
        </div>
      </div>

      <div v-if="assessment" class="assessment">
        <span class="section-label">{{
          t('production.lots.detail.record.execution.assessment')
        }}</span>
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
              >{{ formatDecimal(assessment.actual_setup_minutes) }} min</span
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
            <span class="field-value"
              >{{ assessment.operator?.full_name ?? getEmptyPlaceholder() }} ({{
                formatISODateTime(assessment.created)
              }})</span
            >
          </div>
          <div v-if="assessment.note" class="field field-wide">
            <span class="field-label">{{ t('production.lots.detail.record.execution.note') }}</span>
            <span class="field-value field-note">{{ assessment.note }}</span>
          </div>
        </div>
      </div>

      <div v-if="order.completions?.length" class="completions">
        <span class="section-label">{{
          t('production.lots.detail.record.execution.orderDialog.completions')
        }}</span>
        <div
          v-for="completion in order.completions ?? []"
          :key="completion.id"
          class="completion-row"
        >
          <i class="mdi mdi-check-bold" aria-hidden="true" />
          <span class="field-value">{{ formatQuantity(completion.quantity) }}</span>
          <span class="field-sublabel">{{ completion.completion_date }}</span>
          <span class="field-sublabel">{{
            completion.operator?.full_name ?? getEmptyPlaceholder()
          }}</span>
          <span v-if="completion.recorded_by_id !== completion.operator_id" class="field-sublabel">
            ({{ t('production.lots.detail.record.execution.recordedBy') }}
            {{ completion.recorded_by?.full_name ?? getEmptyPlaceholder() }})
          </span>
          <span v-if="completion.note" class="field-sublabel">, {{ completion.note }}</span>
        </div>
      </div>

      <LotRecordMeta
        :creator="order.creator"
        :created="order.created.slice(0, 10)"
        :changed="order.changed?.slice(0, 10) ?? null"
        :changed-by="{ user: null, name: null }"
      />
    </div>

    <template v-if="order?.status === 'queued' && setupOrder" #footer>
      <span v-tooltip.top="expectedSetupBlocked || undefined">
        <Button
          :label="t('productionQueue.card.actions.expectedSetup')"
          icon="mdi mdi-timer-cog-outline"
          severity="secondary"
          :disabled="expectedSetupBlocked !== ''"
          data-testid="order-expected-setup-open"
          @click="showExpectedSetup = true"
        />
      </span>
      <ExpectedSetupDialog
        v-if="showExpectedSetup"
        v-model:visible="showExpectedSetup"
        :order="setupOrder"
        @saved="saved = $event"
      />
    </template>
  </Dialog>
</template>

<style scoped lang="scss">
.po-detail-dialog-header {
  display: flex;
  flex: 1 1 auto;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-4);
  min-width: 0;
}

.po-detail-dialog-help :deep(.mdi) {
  font-size: var(--font-size-sm);
}

.po-detail {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.po-detail-tags {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: var(--space-2);
}

.detail-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: var(--space-3) var(--space-5);
}

.field {
  min-width: 0;
}

.field-wide {
  grid-column: 1 / -1;
}

.field-value {
  font-size: var(--font-size-sm);
}

.field-sublabel {
  font-size: var(--font-size-xs);
  color: var(--p-text-muted-color);
}

.section-label {
  font-size: var(--font-size-xs);
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--p-text-muted-color);
}

.assessment,
.completions {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  padding-top: var(--space-2);
  border-top: 1px solid var(--p-content-border-color);
}

.field-note {
  white-space: pre-line;
}

.completion-row {
  display: flex;
  align-items: center;
  gap: var(--space-2);
}
</style>
