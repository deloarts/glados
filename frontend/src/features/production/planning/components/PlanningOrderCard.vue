<script setup lang="ts">
// The hover card of an order block on the planning board: the item with its
// thumbnail, the order, lot and project, the planned window and where the
// order stands against its committed day. One card serves the whole board;
// a block opens it on hover or focus.
import { computed, nextTick, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import { formatDateTimeOrDash, formatISODate } from '@/core/utils/dates'
import { useLocaleFormat } from '@/core/i18n/composables/useLocaleFormat'
import { MadeItemThumbnailCell, useMadeItemLabel } from '@/features/made-items'
import { useDeliveryLateTooltip } from '../../composables/useDeliveryLateTooltip'
import { conflictLabelKey, conflictSeverity } from '../../utils/productionOrderConflicts'

import type { ScheduleBoardOrderResponse } from '../../types/scheduleBoardResponse'

const props = defineProps<{
  machineNamesById: Record<number, string>
}>()

const { t } = useI18n()
const { formatNumber } = useLocaleFormat()
const { format: madeItemLabel } = useMadeItemLabel()

// A card opens after a short rest on a block, so sweeping across the board
// does not flash one per block, and closes after a short grace, so the mouse
// can move onto it.
const OPEN_DELAY_MS = 300
const CLOSE_DELAY_MS = 150

const popover = ref()
const order = ref<ScheduleBoardOrderResponse | null>(null)
const overdueSince = ref<string | null>(null)
let timer: ReturnType<typeof setTimeout> | null = null
let shown = false

function clearTimer(): void {
  if (timer) clearTimeout(timer)
  timer = null
}

function open(event: Event, next: ScheduleBoardOrderResponse, nextOverdueSince: string | null): void {
  clearTimer()
  const target = event.currentTarget as HTMLElement
  const show = (): void => {
    order.value = next
    overdueSince.value = nextOverdueSince
    popover.value?.show(event, target)
    // An open card only moves to the new block once its content is drawn.
    if (shown) void nextTick(() => popover.value?.alignOverlay())
    shown = true
  }
  if (shown) show()
  else timer = setTimeout(show, OPEN_DELAY_MS)
}

function close(): void {
  clearTimer()
  timer = setTimeout(() => {
    popover.value?.hide()
    shown = false
  }, CLOSE_DELAY_MS)
}

defineExpose({ open, close })

const likelyOn = computed(() => {
  const current = order.value
  if (!current?.is_floating) return null
  const machine = current.trial_machine_id !== null ? props.machineNamesById[current.trial_machine_id] : undefined
  return machine ? t('productionPlanning.board.likelyOn', { machine }) : t('productionPlanning.board.anyMember')
})

const deliveryLate = useDeliveryLateTooltip(() => order.value)

// Where the order stands against the day the floor was told.
const standing = computed<{ text: string; icon: string; tone: string } | null>(() => {
  const current = order.value
  if (!current) return null
  if (!current.committed_day) {
    return { text: t('productionPlanning.board.provisionalTooltip'), icon: 'mdi-calendar-blank-outline', tone: 'muted' }
  }
  const date = formatISODate(current.committed_day)
  if (current.committed_day_late) {
    return { text: t('productionPlanning.board.lateTooltip', { date }), icon: 'mdi-calendar-alert', tone: 'danger' }
  }
  return { text: t('productionPlanning.board.committedTooltip', { date }), icon: 'mdi-calendar-check', tone: 'primary' }
})
</script>

<template>
  <Popover ref="popover" @hide="shown = false">
    <!-- eslint-disable-next-line vuejs-accessibility/no-static-element-interactions, vuejs-accessibility/mouse-events-have-key-events -- keeps the hover card open while the mouse is on it -->
    <div v-if="order" class="order-card" data-testid="planning-order-card" @mouseenter="clearTimer" @mouseleave="close">
      <div class="order-card-head">
        <MadeItemThumbnailCell :item-id="order.made_item_id" :item-name="order.made_item_part_number" size="4rem" />
        <div class="order-card-title">
          <span class="order-card-item">{{ madeItemLabel(order.made_item_part_number, order.made_item_revision) }}</span>
          <span class="order-card-muted">
            {{ t('productionPlanning.board.card.quantity', { quantity: formatNumber(order.quantity) }) }}
          </span>
          <span v-if="likelyOn" class="order-card-muted">{{ likelyOn }}</span>
        </div>
      </div>

      <dl class="order-card-fields">
        <dt>{{ t('productionSchedule.columns.order') }}</dt>
        <dd>{{ order.production_order_number }}</dd>
        <dt>{{ t('productionSchedule.columns.lot') }}</dt>
        <dd>{{ order.lot_number }}</dd>
        <dt>{{ t('productionSchedule.columns.step') }}</dt>
        <dd>{{ order.lot_position_sequence }}/{{ order.lot_position_count }}</dd>
        <dt>{{ t('productionSchedule.columns.project') }}</dt>
        <dd>{{ order.project_number }}</dd>
        <dt>{{ t('productionSchedule.columns.window') }}</dt>
        <dd>{{ formatDateTimeOrDash(order.planned_start) }} – {{ formatDateTimeOrDash(order.planned_end) }}</dd>
      </dl>

      <div class="order-card-standing">
        <span v-if="standing" :class="`order-card-line order-card-line--${standing.tone}`">
          <i class="mdi" :class="standing.icon" aria-hidden="true" />{{ standing.text }}
        </span>
        <span v-if="deliveryLate" class="order-card-line order-card-line--danger" data-testid="planning-order-card-delivery-late">
          <i class="mdi mdi-clock-alert-outline" aria-hidden="true" />{{ deliveryLate }}
        </span>
        <span v-if="!order.lot_released" class="order-card-line order-card-line--muted" data-testid="planning-order-card-unreleased">
          <i class="mdi mdi-flag-outline" aria-hidden="true" />{{ t('productionSchedule.release.notReleasedTooltip') }}
        </span>
        <span v-if="overdueSince" class="order-card-line order-card-line--danger">
          <i class="mdi mdi-calendar-remove-outline" aria-hidden="true" />
          {{ t('productionPlanning.board.overdueTooltip', { date: formatISODate(overdueSince) }) }}
        </span>
      </div>

      <div v-if="order.conflicts.length > 0" class="order-card-conflicts">
        <Tag
          v-for="conflict in order.conflicts"
          :key="conflict"
          :value="t(conflictLabelKey(conflict))"
          :severity="conflictSeverity[conflict]"
        />
      </div>
    </div>
  </Popover>
</template>

<style scoped lang="scss">
.order-card {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
  width: 22rem;
  padding: var(--space-1);
  font-size: var(--font-size-sm);
}

.order-card-head {
  display: flex;
  align-items: center;
  gap: var(--space-3);
}

.order-card-title {
  display: flex;
  flex-direction: column;
  gap: var(--space-1);
  min-width: 0;
}

.order-card-item {
  font-weight: 600;
  font-size: var(--font-size-md);
  overflow-wrap: anywhere;
}

.order-card-muted {
  color: var(--p-text-muted-color);
}

.order-card-fields {
  display: grid;
  grid-template-columns: auto 1fr;
  gap: var(--space-1) var(--space-3);
  margin: 0;

  dt {
    color: var(--p-text-muted-color);
  }

  dd {
    margin: 0;
  }
}

.order-card-standing {
  display: flex;
  flex-direction: column;
  gap: var(--space-1);

  &:empty {
    display: none;
  }
}

.order-card-line {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2);
}

.order-card-line--primary {
  color: var(--p-primary-color);
}

.order-card-line--muted {
  color: var(--p-text-muted-color);
}

.order-card-line--danger {
  color: var(--p-red-500);
}

.order-card-conflicts {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-1);
}
</style>
