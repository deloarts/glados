<script setup lang="ts">
// The lanes of the planning board over working days: the committed days
// first, then the provisional ones. An order is a block from its planned
// start day to its planned end day, with the item's thumbnail, the project,
// the part and its total time with its machine: green while committed, grey
// and dashed while provisional, orange once its forecast passes the
// committed day. Open work that should have ended before today sits on the
// first day with a red bar on its left.
//
// A queued order can be dragged onto another lane and day when the user may
// place orders; a copy of the block follows the pointer and the drop is
// handed up and saved there. A short move stays a click that opens the order.
import { computed, onBeforeUnmount, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import { formatISODate, weekdayName } from '@/core/utils/dates'
import { useLocaleFormat } from '@/core/i18n/composables/useLocaleFormat'
import { MadeItemThumbnailCell } from '@/features/made-items'
import { isDropLane, isMovable } from '../utils/planningBoardLanes'
import PlanningOrderCard from './PlanningOrderCard.vue'

import type { BoardLane, LaneBlock } from '../utils/planningBoardLanes'
import type { BoardMove } from '../composables/useBoardPlacement'
import type { ScheduleBoardOrderResponse } from '../../types/scheduleBoardResponse'

const props = defineProps<{
  lanes: BoardLane[]
  // The day columns as YYYY-MM-DD, in order.
  days: string[]
  // The last committed day, null before anything is committed.
  committedThrough: string | null
  // How many working days a commitment covers.
  horizonDays?: number | null
  // Picks the orders to highlight, the others fading; null highlights none.
  isHighlighted?: ((order: ScheduleBoardOrderResponse) => boolean) | null
  machineNamesById: Record<number, string>
  // Whether the user may move orders on the board.
  canMove?: boolean
  // The order whose move is being saved.
  pendingOrderId?: number | null
}>()

const emit = defineEmits<{
  openLane: [lane: BoardLane]
  move: [move: BoardMove]
}>()

const { t } = useI18n()
const { formatNumber } = useLocaleFormat()
const card = ref<InstanceType<typeof PlanningOrderCard> | null>(null)

const gridStyle = computed(() => ({ '--board-days': String(props.days.length) }))

// How many day columns the committed band covers.
const committedColumns = computed(() =>
  props.committedThrough === null ? 0 : props.days.filter((day) => day <= props.committedThrough!).length,
)

function dayLabel(day: string): string {
  return `${weekdayName(new Date(`${day}T00:00:00`))} ${formatISODate(day)}`
}

function laneName(lane: BoardLane): string {
  if (lane.kind === 'crews') return t('productionPlanning.board.crews')
  if (lane.kind === 'external') return t('productionPlanning.board.external')
  return lane.name
}

function blockStyle(block: LaneBlock): Record<string, string> {
  return { gridColumn: `${block.first + 2} / ${block.last + 3}`, gridRow: String(block.row + 1) }
}

function orderClass(order: ScheduleBoardOrderResponse): string[] {
  return [
    order.committed_day ? 'block--committed' : 'block--provisional',
    ...(order.committed_day_late ? ['block--late'] : []),
  ]
}

// The last line of a block: the order's total time and the machine it is
// made on, or likely made on while it floats in its pool.
function orderMeta(order: ScheduleBoardOrderResponse, lane: BoardLane): string {
  const duration = t('productionPlanning.board.duration', { hours: hours(order.estimated_duration_minutes) })
  let machine: string | null = lane.kind === 'manual' ? null : lane.name
  if (order.is_floating) {
    const likely = order.trial_machine_id !== null ? props.machineNamesById[order.trial_machine_id] : undefined
    machine = likely ? t('productionPlanning.board.likelyOn', { machine: likely }) : t('productionPlanning.board.anyMember')
  }
  return machine ? `${duration} · ${machine}` : duration
}

// The tooltip of a block, with a last line when the block is overdue.
function withOverdue(block: LaneBlock, text: string): string {
  if (!block.overdueSince) return text
  return `${text}\n${t('productionPlanning.board.overdueTooltip', { date: formatISODate(block.overdueSince) })}`
}

// How far the pointer travels before a press on a block becomes a drag.
const DRAG_THRESHOLD_PX = 5

interface Drag {
  order: ScheduleBoardOrderResponse
  from: BoardLane
  block: HTMLElement
  startX: number
  startY: number
  moving: boolean
}

// The copy of the dragged block that follows the pointer, kept outside the
// board so its scrolling does not clip it.
let ghost: HTMLElement | null = null

const drag = ref<Drag | null>(null)
const target = ref<{ lane: BoardLane; day: string } | null>(null)
// Set after a drag ends, so the click the browser sends next does not open
// the order. The next press clears it, since a drag released away from its
// block sends that block no click.
let swallowClick = false

function isDraggable(order: ScheduleBoardOrderResponse): boolean {
  return !!props.canMove && isMovable(order) && props.pendingOrderId !== order.order_id
}

function onPointerDown(event: PointerEvent, order: ScheduleBoardOrderResponse, lane: BoardLane): void {
  swallowClick = false
  if (event.button !== 0 || !isDraggable(order)) return
  const block = event.currentTarget as HTMLElement
  drag.value = { order, from: lane, block, startX: event.clientX, startY: event.clientY, moving: false }
  window.addEventListener('pointermove', onPointerMove)
  window.addEventListener('pointerup', onPointerUp)
  window.addEventListener('pointercancel', endDrag)
  window.addEventListener('keydown', onKeyDown)
}

// The lane and day under the pointer, from the day cell beneath the blocks.
function targetAt(x: number, y: number): { lane: BoardLane; day: string } | null {
  const cell = document
    .elementsFromPoint(x, y)
    .find((element): element is HTMLElement => element instanceof HTMLElement && !!element.dataset.day)
  const lane = props.lanes.find((candidate) => candidate.key === cell?.dataset.lane)
  return lane && cell?.dataset.day && isDropLane(lane) ? { lane, day: cell.dataset.day } : null
}

function onPointerMove(event: PointerEvent): void {
  const current = drag.value
  if (!current) return
  if (!current.moving) {
    if (Math.hypot(event.clientX - current.startX, event.clientY - current.startY) < DRAG_THRESHOLD_PX) return
    current.moving = true
    card.value?.close()
    ghost = ghostOf(current.block)
  }
  if (ghost) {
    ghost.style.transform = `translate(${event.clientX - current.startX}px, ${event.clientY - current.startY}px)`
  }
  target.value = targetAt(event.clientX, event.clientY)
}

function ghostOf(block: HTMLElement): HTMLElement {
  const rect = block.getBoundingClientRect()
  const copy = block.cloneNode(true) as HTMLElement
  copy.classList.add('block-ghost')
  copy.removeAttribute('data-testid')
  copy.setAttribute('aria-hidden', 'true')
  Object.assign(copy.style, {
    left: `${rect.left}px`,
    top: `${rect.top}px`,
    width: `${rect.width}px`,
    height: `${rect.height}px`,
  })
  document.body.appendChild(copy)
  return copy
}

function onPointerUp(): void {
  const current = drag.value
  const dropped = target.value
  if (current?.moving) {
    swallowClick = true
    if (dropped) emit('move', { order: current.order, from: current.from, to: dropped.lane, day: dropped.day })
  }
  endDrag()
}

function onKeyDown(event: KeyboardEvent): void {
  if (event.key !== 'Escape' || !drag.value?.moving) return
  swallowClick = true
  endDrag()
}

function endDrag(): void {
  ghost?.remove()
  ghost = null
  drag.value = null
  target.value = null
  window.removeEventListener('pointermove', onPointerMove)
  window.removeEventListener('pointerup', onPointerUp)
  window.removeEventListener('pointercancel', endDrag)
  window.removeEventListener('keydown', onKeyDown)
}

function onBlockClick(event: MouseEvent): void {
  if (!swallowClick) return
  swallowClick = false
  event.preventDefault()
  event.stopImmediatePropagation()
}

onBeforeUnmount(endDrag)

function isTarget(lane: BoardLane, day: string): boolean {
  const current = target.value
  // A pool takes no day, so the whole lane lights up.
  return !!current && current.lane.key === lane.key && (lane.poolId !== null || current.day === day)
}

function hours(minutes: number): string {
  return formatNumber(minutes / 60, { minimumFractionDigits: 1, maximumFractionDigits: 1 })
}
</script>

<template>
  <div
    class="planning-board"
    :class="{ 'planning-board--dragging': drag?.moving }"
    :style="gridStyle"
    data-testid="planning-board"
  >
    <div class="board-head">
      <div class="board-row board-band">
        <span class="lane-label" />
        <span
          v-if="committedColumns > 0"
          class="band band--committed"
          :style="{ gridColumn: `2 / span ${committedColumns}` }"
          data-testid="planning-board-committed-band"
        >
          <span class="band-text" data-testid="planning-committed-through">
            {{ t('productionPlanning.board.committedThrough', { date: formatISODate(committedThrough!) }) }}
            <span v-if="horizonDays" class="band-muted">
              · {{ t('productionPlanning.board.horizon', { days: horizonDays }) }}
            </span>
          </span>
        </span>
        <span
          v-if="committedColumns < days.length"
          class="band band--provisional"
          :style="{ gridColumn: `${committedColumns + 2} / span ${days.length - committedColumns}` }"
        >
          <span class="band-text">{{ t('productionPlanning.board.provisionalBand') }}</span>
        </span>
      </div>
      <div class="board-row board-days">
        <span class="lane-label lane-label--head">{{ t('productionPlanning.board.resource') }}</span>
        <span
          v-for="(day, index) in days"
          :key="day"
          class="day-head"
          :class="{ 'day-head--horizon': index === committedColumns && index > 0 }"
        >
          {{ dayLabel(day) }}
        </span>
      </div>
    </div>

    <div
      v-for="lane in lanes"
      :key="lane.key"
      class="board-row lane"
      :class="`lane--${lane.kind}`"
      :data-testid="`planning-lane-${lane.key}`"
    >
      <span class="lane-label" :style="{ gridRow: `1 / span ${lane.rows}` }">
        <button
          v-if="lane.orders"
          type="button"
          class="lane-open"
          :aria-label="t('productionPlanning.board.openLane', { name: laneName(lane) })"
          :data-testid="`planning-lane-open-${lane.key}`"
          @click="emit('openLane', lane)"
        >
          {{ laneName(lane) }}
        </button>
        <span v-else>{{ laneName(lane) }}</span>
        <small v-if="lane.memberNames.length > 0" class="lane-sub">
          {{ t('productionPlanning.board.poolMembers', { members: lane.memberNames.join(', ') }) }}
        </small>
      </span>
      <span
        v-for="(day, index) in days"
        :key="day"
        class="day-cell"
        :class="{
          'day-cell--horizon': index === committedColumns && index > 0,
          'day-cell--target': isTarget(lane, day),
        }"
        :style="{ gridColumn: String(index + 2), gridRow: `1 / span ${lane.rows}` }"
        :data-lane="lane.key"
        :data-day="day"
      />

      <template v-for="block in lane.blocks" :key="block.key">
        <RouterLink
          v-if="block.item.kind === 'order'"
          :to="{ name: 'ProductionOrderDetail', params: { id: block.item.order.order_id } }"
          class="block"
          :class="[
            orderClass(block.item.order),
            {
              'block--overdue': block.overdueSince,
              'block--movable': isDraggable(block.item.order),
              'block--dragged': drag?.moving && drag.order.order_id === block.item.order.order_id,
              'block--pending': pendingOrderId === block.item.order.order_id,
              'block--highlighted': isHighlighted?.(block.item.order) === true,
              'block--faded': isHighlighted?.(block.item.order) === false,
            },
          ]"
          :style="blockStyle(block)"
          :aria-busy="pendingOrderId === block.item.order.order_id"
          draggable="false"
          @pointerdown="onPointerDown($event, block.item.order, lane)"
          @click.capture="onBlockClick"
          @dragstart.prevent
          @mouseenter="!drag?.moving && card?.open($event, block.item.order, block.overdueSince)"
          @mouseleave="card?.close()"
          @focus="card?.open($event, block.item.order, block.overdueSince)"
          @blur="card?.close()"
          data-testid="planning-block"
        >
          <MadeItemThumbnailCell
            class="block-thumb"
            :item-id="block.item.order.made_item_id"
            :item-name="block.item.order.made_item_part_number"
            size="2.25rem"
          />
          <span
            v-if="block.item.order.pinned || !block.item.order.lot_released || block.item.order.delivery_late"
            class="block-marks"
          >
            <i
              v-if="block.item.order.delivery_late"
              class="mdi mdi-clock-alert-outline"
              role="img"
              :aria-label="t('productionOrders.tags.deliveryLate')"
              data-testid="planning-block-delivery-late"
            />
            <i
              v-if="!block.item.order.lot_released"
              class="mdi mdi-flag-outline"
              :aria-label="t('productionSchedule.release.notReleasedTag')"
              data-testid="planning-block-unreleased"
            />
            <i
              v-if="block.item.order.pinned"
              class="mdi mdi-pin"
              :aria-label="t('productionPlanning.board.pinned')"
              data-testid="planning-block-pin"
            />
          </span>
          <span class="block-lines">
            <span class="block-text">{{ block.item.order.project_number }}</span>
            <span class="block-text">{{ block.item.order.made_item_part_number }}</span>
            <small class="block-sub">{{ orderMeta(block.item.order, lane) }}</small>
          </span>
        </RouterLink>
        <span
          v-else-if="block.item.kind === 'crew'"
          class="block block--crew"
          :style="blockStyle(block)"
          v-tooltip.top="
            t('productionPlanning.board.crewOverTooltip', {
              crew: block.item.overload.crewName,
              hours: hours(block.item.overload.overMinutes),
              week: formatISODate(block.item.overload.weekStart),
            })
          "
          data-testid="planning-block-crew"
        >
          <span class="block-text">
            {{ t('productionPlanning.board.crewOver', { crew: block.item.overload.crewName, hours: hours(block.item.overload.overMinutes) }) }}
          </span>
        </span>
        <span
          v-else
          class="block block--external"
          :class="{ 'block--overdue': block.overdueSince }"
          :style="blockStyle(block)"
          v-tooltip.top="
            withOverdue(
              block,
              t('productionPlanning.board.externalTooltip', {
                lot: block.item.step.lotNumber,
                supplier: block.item.step.supplierName,
                date: formatISODate(block.item.step.lastDay),
              }),
            )
          "
          data-testid="planning-block-external"
        >
          <span class="block-text">{{ block.item.step.lotNumber }} {{ block.item.step.supplierName }}</span>
        </span>
      </template>
    </div>
    <PlanningOrderCard ref="card" :machine-names-by-id="machineNamesById" />
  </div>
</template>

<style scoped lang="scss">
.planning-board {
  --board-label-width: 12rem;
  --board-day-width: 9rem;

  display: flex;
  flex-direction: column;
  min-width: calc(var(--board-label-width) + var(--board-days) * var(--board-day-width));
}

// The day headers stay on top and the lane names on the left while the
// board scrolls; both sit above the blocks that scroll beneath them.
.board-head {
  position: sticky;
  top: 0;
  z-index: 3;
  background: var(--p-content-background);
}

.board-row {
  display: grid;
  grid-template-columns: var(--board-label-width) repeat(var(--board-days), minmax(var(--board-day-width), 1fr));
  grid-auto-rows: minmax(2.5rem, auto);
  border-bottom: 1px solid var(--p-content-border-color);
}

.board-band {
  grid-auto-rows: auto;
}

.band {
  padding: var(--space-1) var(--space-2);
  font-size: var(--font-size-xs);
  font-weight: 600;
}

// The text stays beside the lane names while its band scrolls under them.
.band-text {
  position: sticky;
  left: calc(var(--board-label-width) + var(--space-2));
}

.band--committed {
  color: var(--p-primary-color);
  background: color-mix(in srgb, var(--p-primary-color) 10%, transparent);
}

.band-muted {
  font-weight: 400;
  opacity: 0.8;
}

.band--provisional {
  color: var(--p-text-muted-color);
  background: var(--p-content-hover-background);
}

.board-days {
  grid-auto-rows: auto;
}

.day-head {
  padding: var(--space-1) var(--space-2);
  border-left: 1px solid var(--p-content-border-color);
  font-size: var(--font-size-xs);
  color: var(--p-text-muted-color);
  text-align: center;
  white-space: nowrap;
}

// The first provisional day: the committed horizon ends before it.
.day-head--horizon,
.day-cell--horizon {
  border-left: 2px solid var(--p-primary-color);
}

.lane-label {
  position: sticky;
  left: 0;
  z-index: 2;
  grid-column: 1;
  background: var(--p-content-background);
  display: flex;
  flex-direction: column;
  justify-content: center;
  padding: var(--space-1) var(--space-3);
  font-weight: 600;
  font-size: var(--font-size-sm);
  min-width: 0;
}

.lane-label--head {
  font-weight: 400;
  font-size: var(--font-size-xs);
  color: var(--p-text-muted-color);
}

.lane--pool {
  background: var(--p-content-hover-background);

  // The hover colour is see-through, so it is laid over the opaque one.
  .lane-label {
    background-color: var(--p-content-background);
    background-image: linear-gradient(var(--p-content-hover-background), var(--p-content-hover-background));
  }
}

// A member's name is indented behind a line, drawn inside the label so
// nothing scrolls through the indent.
.lane--member .lane-label {
  padding-left: calc(var(--space-3) * 2);

  &::before {
    content: '';
    position: absolute;
    top: 0;
    bottom: 0;
    left: var(--space-3);
    border-left: 2px solid var(--p-content-border-color);
  }
}

.lane-open {
  padding: 0;
  border: 0;
  background: none;
  font: inherit;
  color: inherit;
  text-align: left;
  cursor: pointer;

  &:hover,
  &:focus-visible {
    color: var(--p-primary-color);
    text-decoration: underline;
  }
}

.lane-sub {
  font-weight: 400;
  color: var(--p-text-muted-color);
  font-size: var(--font-size-xs);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.day-cell {
  border-left: 1px solid var(--p-content-border-color);
}

.day-cell--target {
  border-radius: var(--p-content-border-radius);
  outline: 2px dashed var(--p-primary-color);
  outline-offset: -3px;
  background: color-mix(in srgb, var(--p-primary-color) 10%, transparent);
}

// While a block is dragged the pointer shows the move everywhere, and no
// text is selected along the way.
.planning-board--dragging {
  cursor: grabbing;
  user-select: none;

  .block {
    pointer-events: none;
  }
}

.block {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: center;
  gap: var(--space-2);
  min-width: 0;
  margin: calc(var(--space-1) / 2);
  // Tight on the left, where the thumbnail sits, and room on the right for the pin.
  padding: calc(var(--space-1) / 2) var(--space-3) calc(var(--space-1) / 2) calc(var(--space-1) / 2);
  border-radius: var(--p-content-border-radius);
  font-size: var(--font-size-xs);
  line-height: 1.25;
  text-decoration: none;
  color: var(--p-text-color);
}

.block-thumb {
  flex-shrink: 0;
}

.block-lines {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.block-text,
.block-sub {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.block-sub {
  opacity: 0.85;
}

// The block colours are OpenVue's severity colours, as its buttons show
// them: success, secondary, warn, danger and help.
.block--committed {
  background: color-mix(in srgb, var(--p-button-success-background) 85%, transparent);
  border: 1px dashed var(--p-button-success-border-color);
  color: var(--p-button-success-color);
}

.block--provisional {
  background: color-mix(in srgb, var(--p-button-secondary-background) 85%, transparent);
  border: 1px dashed var(--p-text-muted-color);
  color: var(--p-button-secondary-color);
}

// After committed, so an order that misses its committed day wins.
.block--late {
  background: color-mix(in srgb, var(--p-button-warn-background) 85%, transparent);
  border-color: var(--p-button-warn-border-color);
  color: var(--p-button-warn-color);
}

.block--highlighted {
  outline: 2px solid var(--p-primary-color);
  outline-offset: 1px;
}

.block--faded {
  opacity: 0.25;
}

a.block:hover,
a.block:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: 1px;
}

.block--movable {
  cursor: grab;
}

.block--dragged {
  opacity: 0.4;
}

.block--pending {
  opacity: 0.6;
  cursor: progress;
}

// The pin and the marks of a late delivery and of a lot not released yet, in
// the top right corner and outside the flow, so they change no height.
.block-marks {
  position: absolute;
  top: calc(var(--space-1) / 2);
  right: calc(var(--space-1) / 2);
  display: inline-flex;
  gap: calc(var(--space-1) / 2);
  font-size: var(--font-size-sm);
  line-height: 1;
}

// Outside the board, so none of its rules reach it.
.block-ghost {
  position: fixed;
  z-index: 1000;
  margin: 0;
  pointer-events: none;
  opacity: 0.9;
  box-shadow: var(--p-overlay-popover-shadow);
  cursor: grabbing;
}

.block--crew {
  background: color-mix(in srgb, var(--p-button-help-background) 18%, transparent);
  border: 1px dashed var(--p-button-help-background);
}

.block--external {
  background: var(--p-content-hover-background);
  border: 1px dashed var(--p-content-border-color);
  color: var(--p-text-muted-color);
}

// Last, so its bar wins over the border of every other block style.
.block--overdue {
  border-left: 4px solid var(--p-button-danger-background);
}
</style>
