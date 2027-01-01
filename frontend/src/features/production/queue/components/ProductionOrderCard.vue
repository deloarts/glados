<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import { hasAction } from '@/core/utils/lifecycleActions'
import {
  isProductionOrderLocked,
  productionOrderPrioritySeverity,
  productionOrderStatusSeverity,
} from '../../utils/productionOrderStatus'
import {
  conflictLabelKey,
  conflictSeverity,
  conflictTooltipKey,
  orderConflicts,
} from '../../utils/productionOrderConflicts'
import { useSourceMaterialCache } from '../composables/useSourceMaterialCache'
import { useOrderCardMoreMenu } from '../composables/useOrderCardMoreMenu'
import { useOrderActionGuards } from '../composables/useOrderActionGuards'
import {
  useProductionOrderPrint,
  type OrderPrintClassifier,
} from '../composables/useProductionOrderPrint'
import { useLotDetail } from '@/shared/composables/useLotDetail'
import { disabledItemTooltipPt } from '@/shared/utils/menuItemTooltip'
import { formatDateOrDash, formatISODate } from '@/core/utils/dates'
import { formatMinutesDuration } from '../../utils/lotStepDisplay'
import { useLocaleFormat } from '@/core/i18n/composables/useLocaleFormat'

import { MadeItemThumbnailCell } from '@/features/made-items'
import { useMadeItemLabel } from '@/features/made-items'
import type { ProductionOrderResponse, ScheduleConflict } from '../../types/productionOrdersResponse'
import type { LotResponse } from '../../types/productionLotsResponse'
import { getEmptyPlaceholder } from '@/core/utils/emptyValue'
import CommittedDayMark from '../../components/CommittedDayMark.vue'
import DeliveryLateMark from '../../components/DeliveryLateMark.vue'
import ExpectedSetupDialog from '../../components/ExpectedSetupDialog.vue'

const props = withDefaults(
  defineProps<{
    order: ProductionOrderResponse
    canWrite: boolean
    canManage: boolean
    draggable?: boolean
    // null while the lot is not loaded.
    processMethod?: string | null
    lot?: LotResponse | null
    // Manual-work columns have no machine, so no_machine_assigned is noise.
    hideNoMachineConflict?: boolean
    // The order's place in a dispatch list, shown before the headline.
    position?: number | null
    // Starting it skips orders ahead of it in the machine's sequence.
    outOfSequence?: boolean
  }>(),
  {
    draggable: true,
    processMethod: null,
    lot: null,
    hideNoMachineConflict: false,
    position: null,
    outOfSequence: false,
  },
)

const emit = defineEmits<{
  start: [order: ProductionOrderResponse]
  pause: [order: ProductionOrderResponse]
  cancel: [order: ProductionOrderResponse]
  split: [order: ProductionOrderResponse]
  merge: [order: ProductionOrderResponse]
  complete: [order: ProductionOrderResponse]
  scrap: [order: ProductionOrderResponse]
  'toggle-pin': [order: ProductionOrderResponse]
  uncommit: [order: ProductionOrderResponse]
}>()

const { t } = useI18n()
const { resolve: resolveSourceItem } = useSourceMaterialCache()
const { openLotDetail } = useLotDetail()
const { format: madeItemLabel } = useMadeItemLabel()
const { formatNumber } = useLocaleFormat()

const { canPrint, printing, print } = useProductionOrderPrint()

function onPrint(classifier: OrderPrintClassifier): void {
  void print(props.order, classifier)
}

const locked = computed(() => isProductionOrderLocked(props.order))
// A completed or canceled order has no action bar; inside it, the order's
// actions decide what the card offers.
const isTerminal = computed(
  () => props.order.status === 'completed' || props.order.status === 'canceled',
)
const {
  canOperateInspection,
  startBlocked,
  writeBlocked,
  manageBlocked,
  completeBlocked,
  scrapBlocked,
  startBlockedTooltip,
} = useOrderActionGuards({
  order: () => props.order,
  lot: () => props.lot,
  canWrite: () => props.canWrite,
  canManage: () => props.canManage,
  outOfSequence: () => props.outOfSequence,
})

const visibleConflicts = computed<ScheduleConflict[]>(() =>
  orderConflicts(props.order).filter(
    (c) => !(props.hideNoMachineConflict && c === 'no_machine_assigned'),
  ),
)

const massDisplayValue = computed(() => {
  const mass = props.order.made_item_mass
  return mass === null
    ? null
    : formatNumber(mass / 1000, { minimumFractionDigits: 2, maximumFractionDigits: 2 })
})

// Only resolvable when sourced from stock; cached across cards.
const sourceItem = computed(() => resolveSourceItem(props.lot?.source_item_id ?? null))

const materialMismatch = computed(() => {
  const expected = props.order.made_item_material
  const actual = sourceItem.value?.material
  if (!expected || !actual) return false
  return expected.trim().toLowerCase() !== actual.trim().toLowerCase()
})

const sourceOrderStateLabel = computed(() => {
  const lot = props.lot
  if (!lot || !lot.source_order_id) return null
  if (lot.source_delivery_date) {
    return t('productionQueue.card.sourceDelivered', {
      date: formatISODate(lot.source_delivery_date),
    })
  }
  if (lot.source_expected_delivery_date) {
    return t('productionQueue.card.sourceExpected', {
      date: formatISODate(lot.source_expected_delivery_date),
    })
  }
  return t('productionQueue.card.sourceOrdered', { number: lot.source_order_number })
})

const moreMenu = ref()
const showExpectedSetup = ref(false)
const moreMenuItems = useOrderCardMoreMenu({
  order: () => props.order,
  writeBlocked,
  manageBlocked,
  scrapBlocked,
  run: {
    split: () => emit('split', props.order),
    merge: () => emit('merge', props.order),
    uncommit: () => emit('uncommit', props.order),
    scrap: () => emit('scrap', props.order),
    cancel: () => emit('cancel', props.order),
  },
  openExpectedSetup: () => (showExpectedSetup.value = true),
})

function toggleMoreMenu(event: Event): void {
  moreMenu.value?.toggle(event)
}
</script>


<template>
  <div class="order-card" :class="{ locked }">
    <div class="order-card-header">
      <span
        v-if="draggable && !locked"
        class="drag-handle"
        v-tooltip.top="t('productionQueue.card.dragHint')"
      >
        <i class="mdi mdi-drag-vertical" aria-hidden="true" />
      </span>
      <span
        v-else-if="draggable && locked"
        class="drag-handle-locked"
        v-tooltip.top="
          order.pinned
            ? t('productionQueue.card.lockedPinned')
            : t('productionQueue.card.lockedInProgress')
        "
      >
        <i class="mdi mdi-lock-outline" aria-hidden="true" />
      </span>
      <span v-else class="drag-handle-spacer" />
      <span v-if="position !== null" class="position-number" data-testid="order-card-position"
        >{{ position }}</span
      >
      <span class="order-headline">
        {{ madeItemLabel(order.made_item_part_number, order.made_item_revision) }}
        <span v-if="order.lot_position_count > 1" class="position-suffix"
          >· Pos {{ order.lot_position_sequence }}/{{ order.lot_position_count }}</span
        >
      </span>
      <CommittedDayMark
        v-if="order.committed && order.committed_day"
        :committed-day="order.committed_day"
        :late="order.committed_day_late"
        data-testid="order-card-committed"
      />
      <DeliveryLateMark :order="order" quiet data-testid="order-card-delivery-late" />
      <Button
        icon="mdi mdi-tag-outline"
        text
        rounded
        size="small"
        severity="secondary"
        :disabled="!canPrint || printing === 'production_order_label'"
        :aria-label="t('productionQueue.card.printLabel')"
        v-tooltip.top="t('productionQueue.card.printLabel')"
        @click="onPrint('production_order_label')"
      />
      <Button
        icon="mdi mdi-file-document-outline"
        text
        rounded
        size="small"
        severity="secondary"
        :disabled="!canPrint || printing === 'production_order_docket'"
        :aria-label="t('productionQueue.card.printDocket')"
        v-tooltip.top="t('productionQueue.card.printDocket')"
        @click="onPrint('production_order_docket')"
      />
      <span v-tooltip.top="manageBlocked || undefined">
        <Button
          :icon="order.pinned ? 'mdi mdi-pin' : 'mdi mdi-pin-outline'"
          text
          rounded
          size="small"
          :severity="order.pinned ? 'warn' : 'secondary'"
          :disabled="!canManage"
          :aria-label="order.pinned ? t('productionQueue.card.unpin') : t('productionQueue.card.pin')"
          v-tooltip.top="
            order.pinned ? t('productionQueue.card.unpin') : t('productionQueue.card.pin')
          "
          data-testid="order-card-pin"
          @click="emit('toggle-pin', order)"
        />
      </span>
    </div>

    <span class="datum-value">
      <a
        class="lot-link"
        role="button"
        tabindex="0"
        @click.stop="openLotDetail(order.lot_id)"
        @keydown.enter.stop="openLotDetail(order.lot_id)"
      >
        {{ order.lot_number }}
      </a>
    </span>

    <div class="order-card-body">
      <div class="tags-row">
        <Tag
          :value="t(`productionQueue.status.${order.status}`)"
          :severity="productionOrderStatusSeverity[order.status]"
        />
        <Tag
          :value="t(`productionQueue.priority.${order.priority}`)"
          :severity="productionOrderPrioritySeverity[order.priority]"
        />
        <Tag
          v-if="!order.lot_released"
          :value="t('productionSchedule.release.notReleasedTag')"
          severity="secondary"
          icon="mdi mdi-flag-outline"
          v-tooltip.top="t('productionSchedule.release.notReleasedTooltip')"
          data-testid="order-card-unreleased"
        />
        <Tag
          v-for="conflict in visibleConflicts"
          :key="conflict"
          :value="t(conflictLabelKey(conflict))"
          :severity="conflictSeverity[conflict]"
          icon="mdi mdi-alert"
          v-tooltip.top="t(conflictTooltipKey(conflict))"
        />
        <Tag
          v-if="materialMismatch"
          :value="t('productionQueue.card.materialMismatch')"
          severity="warn"
          icon="mdi mdi-alert"
          v-tooltip.top="
            t('productionQueue.card.materialMismatchTooltip', {
              expected: order.made_item_material,
              actual: sourceItem?.material,
            })
          "
        />
      </div>

      <div class="item-summary-row">
        <MadeItemThumbnailCell
          :item-id="order.made_item_id"
          :item-name="order.made_item_part_number"
          :size="'4.2rem'"
          no-image-icon="mdi mdi-image-outline"
          style="margin-right: var(--space-2)"
        />

        <div class="datum-grid">
          <span class="datum-label">{{ t('productionQueue.card.quantity') }}</span>
          <span class="datum-value">{{ order.quantity_completed }} / {{ order.quantity }}</span>

          <span class="datum-label">{{ t('productionQueue.card.processMethod') }}</span>
          <span class="datum-value">{{ processMethod ?? getEmptyPlaceholder() }}</span>

          <span class="datum-label">{{ t('production.lots.detail.record.execution.estimated') }}</span>
          <span class="datum-value">{{ formatMinutesDuration(order.estimated_duration_minutes) }}</span>

          <template v-if="order.planned_start">
            <span class="datum-label">{{ t('production.lots.detail.record.execution.planned') }}</span>
            <span class="datum-value"
              >{{ formatDateOrDash(order.planned_start) }} → {{ formatDateOrDash(order.planned_end) }}</span
            >
          </template>

          <span class="datum-label">{{ t('productionQueue.card.material') }}</span>
          <span class="datum-value">{{ order.made_item_material ?? getEmptyPlaceholder() }}</span>

          <span class="datum-label">{{ t('productionQueue.card.mass') }}</span>
          <span class="datum-value">{{
            massDisplayValue === null
              ? getEmptyPlaceholder()
              : t('productionQueue.card.massValue', { kg: massDisplayValue })
          }}</span>

          <span class="datum-label">{{ t('productionQueue.card.sourceMaterial') }}</span>
          <span class="datum-value source-material-value">
            <span>{{
              lot?.source_label || order.made_item_base_size || getEmptyPlaceholder()
            }}</span>
            <span v-if="lot?.source_sublabel" class="source-material-sublabel">{{
              lot.source_sublabel
            }}</span>
            <span v-if="sourceItem?.manufacturer_name" class="source-material-sublabel">{{
              sourceItem.manufacturer_name
            }}</span>
            <span v-if="sourceOrderStateLabel" class="source-material-sublabel">{{
              sourceOrderStateLabel
            }}</span>
          </span>
        </div>
      </div>

      <div v-if="order.note" class="note">{{ order.note }}</div>
    </div>

    <div v-if="!isTerminal" class="order-card-actions">
      <span v-if="order.status === 'queued'" v-tooltip.top="startBlockedTooltip">
        <Button
          :label="
            outOfSequence
              ? t('productionQueue.card.actions.startOutOfSequence')
              : t('productionQueue.card.actions.start')
          "
          icon="mdi mdi-play"
          size="small"
          :severity="outOfSequence ? 'warn' : 'success'"
          :disabled="!canWrite || startBlocked"
          data-testid="order-card-start"
          @click="emit('start', order)"
        />
      </span>
      <span v-if="order.status === 'paused'" v-tooltip.top="startBlockedTooltip">
        <Button
          :label="t('productionQueue.card.actions.resume')"
          icon="mdi mdi-play-circle-outline"
          size="small"
          severity="success"
          :disabled="!canWrite || startBlocked"
          data-testid="order-card-resume"
          @click="emit('start', order)"
        />
      </span>
      <span v-if="hasAction(order, 'pause')" v-tooltip.top="writeBlocked || undefined">
        <Button
          :label="t('productionQueue.card.actions.pause')"
          icon="mdi mdi-pause"
          size="small"
          severity="warn"
          :disabled="!canWrite"
          data-testid="order-card-pause"
          @click="emit('pause', order)"
        />
      </span>
      <span v-if="hasAction(order, 'record_completion')" v-tooltip.top="completeBlocked">
        <Button
          :label="t('productionQueue.card.actions.complete')"
          icon="mdi mdi-check"
          size="small"
          severity="success"
          :disabled="!canWrite || !canOperateInspection"
          data-testid="order-card-complete"
          @click="emit('complete', order)"
        />
      </span>
      <span v-tooltip.top="writeBlocked || undefined">
        <Button
          icon="mdi mdi-dots-horizontal"
          size="small"
          severity="secondary"
          outlined
          :disabled="!canWrite"
          :aria-label="t('productionQueue.card.actions.more')"
          v-tooltip.top="t('productionQueue.card.actions.more')"
          data-testid="order-card-more"
          @click="toggleMoreMenu"
        />
      </span>
      <Menu ref="moreMenu" :model="moreMenuItems" popup :pt="disabledItemTooltipPt" />
    </div>
    <ExpectedSetupDialog v-if="showExpectedSetup" v-model:visible="showExpectedSetup" :order="order" />
  </div>
</template>

<style scoped lang="scss">
.order-card {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  padding: var(--space-3);
  border-radius: var(--p-content-border-radius);
  border: 1px solid var(--p-content-border-color);
  background: var(--p-content-background);

  &.locked {
    background: var(--p-content-hover-background);
  }
}

.order-card-header {
  display: flex;
  align-items: center;
  gap: var(--space-1);
}

.drag-handle {
  display: inline-flex;
  align-items: center;
  cursor: grab;
  color: var(--p-text-muted-color);
}

.drag-handle-locked {
  display: inline-flex;
  align-items: center;
  cursor: not-allowed;
  color: var(--p-text-muted-color);
  opacity: 0.6;
}

.drag-handle-spacer {
  display: inline-flex;
  width: 1.2rem;
}

.order-headline {
  font-weight: 600;
  font-size: var(--font-size-md);
  flex: 1 1 auto;
}

.position-number {
  font-weight: 600;
  color: var(--p-text-muted-color);
  min-width: 1.5rem;
}

.position-suffix {
  font-weight: 400;
  color: var(--p-text-muted-color);
}

.order-card-body {
  display: flex;
  flex-direction: column;
  gap: var(--space-1);
}

.lot-link {
  color: var(--p-primary-color);
  text-decoration: none;
  width: fit-content;

  &:hover {
    text-decoration: underline;
  }
}

.lot-step {
  color: var(--p-text-muted-color);
}

.datum-grid {
  display: grid;
  grid-template-columns: 6rem auto;
  column-gap: var(--space-2);
  row-gap: var(--space-1);
  font-size: var(--font-size-sm);
}

.datum-label {
  color: var(--p-text-muted-color);
}

.datum-value {
  justify-self: start;
  min-width: 0;
}

.source-material-value {
  display: flex;
  flex-direction: column;
  gap: var(--space-1);
}

.source-material-sublabel {
  font-size: var(--font-size-xs);
  color: var(--p-text-muted-color);
}

.item-summary-row {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  padding-top: var(--space-1);
  padding-bottom: var(--space-2);
}

.tags-row {
  display: flex;
  gap: var(--space-1);
  flex-wrap: wrap;
  padding-top: var(--space-1);
  padding-bottom: var(--space-3);
}

.note {
  font-size: var(--font-size-sm);
  color: var(--p-text-muted-color);
  white-space: pre-wrap;
}

.order-card-actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-1);
}
</style>
