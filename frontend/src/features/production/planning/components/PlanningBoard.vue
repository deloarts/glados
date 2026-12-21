<script setup lang="ts">
// The lanes of the planning board over working days: the committed days
// first, then the provisional ones. An order is a block from its planned
// start day to its planned end day, solid while committed, dashed while
// provisional, and outlined red once its forecast passes the committed day.
// Open work that should have ended before today sits on the first day with a
// red bar on its left.
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import { formatISODate, weekdayName } from '@/core/utils/dates'
import { useLocaleFormat } from '@/core/i18n/composables/useLocaleFormat'
import { useMadeItemLabel } from '@/features/made-items'
import { isPastCommittedDay } from '../utils/planningBoardLanes'

import type { BoardLane, LaneBlock } from '../utils/planningBoardLanes'
import type { ScheduleBoardOrderResponse } from '../../types/scheduleBoardResponse'

const props = defineProps<{
  lanes: BoardLane[]
  // The day columns as YYYY-MM-DD, in order.
  days: string[]
  // The last committed day, null before anything is committed.
  committedThrough: string | null
  machineNamesById: Record<number, string>
}>()

const emit = defineEmits<{
  openLane: [lane: BoardLane]
}>()

const { t } = useI18n()
const { formatNumber } = useLocaleFormat()
const { format: madeItemLabel } = useMadeItemLabel()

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
    ...(isPastCommittedDay(order) ? ['block--late'] : []),
  ]
}

function orderSub(order: ScheduleBoardOrderResponse): string | null {
  if (!order.is_floating) return null
  const machine = order.trial_machine_id !== null ? props.machineNamesById[order.trial_machine_id] : undefined
  return machine ? t('productionPlanning.board.likelyOn', { machine }) : t('productionPlanning.board.anyMember')
}

// The tooltip of a block, with a last line when the block is overdue.
function withOverdue(block: LaneBlock, text: string): string {
  if (!block.overdueSince) return text
  return `${text}\n${t('productionPlanning.board.overdueTooltip', { date: formatISODate(block.overdueSince) })}`
}

function orderTooltip(order: ScheduleBoardOrderResponse): string {
  const lines = [
    t('productionPlanning.board.orderTooltip', {
      order: order.production_order_number,
      lot: order.lot_number,
      item: madeItemLabel(order.made_item_part_number, order.made_item_revision),
    }),
  ]
  if (!order.committed_day) lines.push(t('productionPlanning.board.provisionalTooltip'))
  else if (isPastCommittedDay(order)) {
    lines.push(t('productionPlanning.board.lateTooltip', { date: formatISODate(order.committed_day) }))
  } else lines.push(t('productionPlanning.board.committedTooltip', { date: formatISODate(order.committed_day) }))
  return lines.join('\n')
}

function hours(minutes: number): string {
  return formatNumber(minutes / 60, { minimumFractionDigits: 1, maximumFractionDigits: 1 })
}
</script>

<template>
  <div class="planning-board" :style="gridStyle" data-testid="planning-board">
    <div class="board-head">
      <div class="board-row board-band">
        <span class="lane-label" />
        <span
          v-if="committedColumns > 0"
          class="band band--committed"
          :style="{ gridColumn: `2 / span ${committedColumns}` }"
          data-testid="planning-board-committed-band"
        >
          <span class="band-text">{{ t('productionPlanning.board.committedBand') }}</span>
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
        :class="{ 'day-cell--horizon': index === committedColumns && index > 0 }"
        :style="{ gridColumn: String(index + 2), gridRow: `1 / span ${lane.rows}` }"
      />

      <template v-for="block in lane.blocks" :key="block.key">
        <RouterLink
          v-if="block.item.kind === 'order'"
          :to="{ name: 'ProductionOrderDetail', params: { id: block.item.order.order_id } }"
          class="block"
          :class="[orderClass(block.item.order), { 'block--overdue': block.overdueSince }]"
          :style="blockStyle(block)"
          v-tooltip.top="withOverdue(block, orderTooltip(block.item.order))"
          data-testid="planning-block"
        >
          <span class="block-text">
            {{ block.item.order.project_number }} {{ block.item.order.made_item_part_number }}
          </span>
          <small v-if="orderSub(block.item.order)" class="block-sub">{{ orderSub(block.item.order) }}</small>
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
  </div>
</template>

<style scoped lang="scss">
.planning-board {
  --board-label-width: 12rem;
  --board-day-width: 7.5rem;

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

.block {
  z-index: 1;
  display: flex;
  flex-direction: column;
  justify-content: center;
  min-width: 0;
  margin: calc(var(--space-1) / 2);
  padding: calc(var(--space-1) / 2) var(--space-2);
  border-radius: var(--p-content-border-radius);
  font-size: var(--font-size-xs);
  line-height: 1.25;
  text-decoration: none;
  color: var(--p-text-color);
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

.block--committed {
  background: var(--p-primary-color);
  color: var(--p-primary-contrast-color);
}

.block--provisional {
  background: color-mix(in srgb, var(--p-primary-color) 12%, transparent);
  border: 1px dashed var(--p-primary-color);
}

.block--late {
  box-shadow: inset 0 0 0 2px var(--p-red-500);
}

a.block:hover,
a.block:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: 1px;
}

.block--crew {
  background: color-mix(in srgb, var(--p-orange-500) 18%, transparent);
  border: 1px solid var(--p-orange-500);
}

.block--external {
  background: var(--p-content-hover-background);
  border: 1px solid var(--p-content-border-color);
  color: var(--p-text-muted-color);
}

// Last, so its bar wins over the border of every other block style.
.block--overdue {
  border-left: 4px solid var(--p-red-500);
}
</style>
