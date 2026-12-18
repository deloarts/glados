<script setup lang="ts">
// The orders an Auto-Plan draft places, one line each: where the order sits,
// when it starts, how far its start moves and its conflicts. The window
// before the run shows in the tooltip of the start. A late order is marked as
// becoming late only when the draft turns its lot red.
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { storeToRefs } from 'pinia'

import { TABLE_DEFAULT_ROWS, TABLE_ROWS_PER_PAGE_OPTIONS } from '@/core/constants/table'
import { useLayoutStore } from '@/core/stores/layoutStore'
import { formatDateTimeOrDash } from '@/core/utils/dates'
import { getEmptyPlaceholder } from '@/core/utils/emptyValue'
import EmptyState from '@/shared/components/EmptyState.vue'
import { useMadeItemLabel } from '@/features/made-items'
import { useAutoPlanTargetLabels } from '../composables/useAutoPlanTargetLabels'
import {
  conflictLabelKey,
  conflictSeverity,
  conflictTooltipKey,
} from '../utils/productionOrderConflicts'
import { redatedShift } from '../utils/autoPlanRedated'
import { becomesLate } from '../utils/autoPlanLateness'

import type { AutoPlanOrderDiffResponse } from '../types/scheduleBoardResponse'
import type { ScheduleConflict } from '../types/productionOrdersResponse'

const props = defineProps<{
  rows: AutoPlanOrderDiffResponse[]
  lateLots: Set<string>
  machineNameById: Record<number, string>
  poolNameById: Record<number, string>
}>()

const { t } = useI18n()
const { format: madeItemLabel } = useMadeItemLabel()
const { isTableGridlinesEnabled, isTableStripedEnabled } = storeToRefs(useLayoutStore())
const { placeLabel, formatWindow } = useAutoPlanTargetLabels(
  () => props.machineNameById,
  () => props.poolNameById,
)

type ShiftKind = 'earlier' | 'later' | 'same' | 'dated' | 'undated'

function shiftOf(row: AutoPlanOrderDiffResponse): { kind: ShiftKind; days: number } {
  const shift = redatedShift(row)
  return shift.days === 0 && (shift.kind === 'earlier' || shift.kind === 'later')
    ? { kind: 'same', days: 0 }
    : shift
}

function moved(row: AutoPlanOrderDiffResponse): boolean {
  return (
    row.before_machine_id !== row.after_machine_id ||
    row.before_machine_pool_id !== row.after_machine_pool_id
  )
}

type Filter = 'all' | 'later' | 'earlier' | 'moved'
const filter = ref<Filter>('all')

const matches: Record<Filter, (row: AutoPlanOrderDiffResponse) => boolean> = {
  all: () => true,
  later: (row) => shiftOf(row).kind === 'later',
  earlier: (row) => shiftOf(row).kind === 'earlier',
  moved,
}

const filterOptions = computed(() =>
  (['all', 'later', 'earlier', 'moved'] as const).map((value) => ({
    value,
    label: t(`productionSchedule.autoPlan.placed.filter.${value}`, {
      count: props.rows.filter(matches[value]).length,
    }),
  })),
)

const visibleRows = computed(() => props.rows.filter(matches[filter.value]))

const first = ref(0)
const pageRows = ref(TABLE_DEFAULT_ROWS)

const shiftSeverity: Record<ShiftKind, string> = {
  earlier: 'success',
  later: 'warn',
  same: 'secondary',
  dated: 'info',
  undated: 'secondary',
}

function shiftLabel(row: AutoPlanOrderDiffResponse): string {
  const shift = shiftOf(row)
  if (shift.kind === 'same') return t('productionSchedule.autoPlan.placed.sameDay')
  const key = `productionSchedule.autoPlan.redated.shift.${shift.kind}`
  return shift.kind === 'earlier' || shift.kind === 'later'
    ? t(key, { count: shift.days }, shift.days)
    : t(key)
}

function windowTooltip(row: AutoPlanOrderDiffResponse): string {
  return t('productionSchedule.autoPlan.placed.window', {
    before: formatWindow(row.before_planned_start, row.before_planned_end),
    after: formatWindow(row.after_planned_start, row.after_planned_end),
  })
}

interface ConflictTag {
  key: string
  label: string
  severity: string
  tooltip: string
}

// A missed target date reads as becoming late only when the draft causes
// it; otherwise it is muted, since the order was late before the run.
function conflictTags(row: AutoPlanOrderDiffResponse): ConflictTag[] {
  return (row.conflicts ?? []).map((conflict) => {
    if (conflict === 'past_target_date') {
      const key = becomesLate(row, props.lateLots) ? 'becomesLate' : 'lateBefore'
      return {
        key: conflict,
        label: t(`productionSchedule.autoPlan.placed.${key}`),
        severity: key === 'becomesLate' ? 'danger' : 'secondary',
        tooltip: t(`productionSchedule.autoPlan.placed.${key}Tooltip`),
      }
    }
    const known = conflict as ScheduleConflict
    return {
      key: conflict,
      label: t(conflictLabelKey(known)),
      severity: conflictSeverity[known],
      tooltip: t(conflictTooltipKey(known)),
    }
  })
}
</script>

<template>
  <section class="autoplan-results" data-testid="autoplan-placed">
    <p v-if="rows.length === 0" class="empty-note">{{ t('productionSchedule.autoPlan.noProposals') }}</p>
    <template v-else>
      <SelectButton
        v-model="filter"
        :options="filterOptions"
        option-label="label"
        option-value="value"
        :allow-empty="false"
        size="small"
        data-testid="autoplan-placed-filter"
      />
      <DataTable
        :value="visibleRows"
        data-key="order_id"
        v-model:first="first"
        v-model:rows="pageRows"
        paginator
        always-show-paginator
        :rows-per-page-options="TABLE_ROWS_PER_PAGE_OPTIONS"
        scrollable
        scroll-height="flex"
        size="small"
        :show-gridlines="isTableGridlinesEnabled"
        :striped-rows="isTableStripedEnabled"
      >
        <template #empty>
          <EmptyState />
        </template>
        <Column header="#" class="column-fit" body-class="row-number">
          <template #body="{ index }">{{ first + index + 1 }}</template>
        </Column>
        <Column field="production_order_number" class="column-fit" :header="t('productionSchedule.columns.order')" />
        <Column field="lot_number" class="column-fit" :header="t('productionSchedule.columns.lot')" />
        <Column class="column-fit" :header="t('productionSchedule.columns.item')">
          <template #body="{ data }: { data: AutoPlanOrderDiffResponse }">
            {{ madeItemLabel(data.made_item_part_number, data.made_item_revision) }}
          </template>
        </Column>
        <Column class="column-fit" :header="t('productionSchedule.autoPlan.placed.columns.where')">
          <template #body="{ data }: { data: AutoPlanOrderDiffResponse }">
            <span v-if="moved(data)" class="text-muted"
              >{{ placeLabel(data.before_machine_id, data.before_machine_pool_id) }} →
            </span>
            <span>{{ placeLabel(data.after_machine_id, data.after_machine_pool_id) }}</span>
          </template>
        </Column>
        <Column class="column-fit" :header="t('productionSchedule.autoPlan.placed.columns.starts')">
          <template #body="{ data }: { data: AutoPlanOrderDiffResponse }">
            <span v-tooltip.top="windowTooltip(data)">{{ formatDateTimeOrDash(data.after_planned_start) }}</span>
          </template>
        </Column>
        <Column class="column-fit" :header="t('productionSchedule.autoPlan.placed.columns.shift')">
          <template #body="{ data }: { data: AutoPlanOrderDiffResponse }">
            <Tag :value="shiftLabel(data)" :severity="shiftSeverity[shiftOf(data).kind]" />
          </template>
        </Column>
        <Column class="column-fit" :header="t('productionSchedule.columns.conflicts')">
          <template #body="{ data }: { data: AutoPlanOrderDiffResponse }">
            <div class="conflict-tags">
              <Tag
                v-for="tag in conflictTags(data)"
                :key="tag.key"
                :value="tag.label"
                :severity="tag.severity"
                icon="mdi mdi-alert"
                v-tooltip.top="tag.tooltip"
              />
              <span v-if="conflictTags(data).length === 0" class="text-muted">{{ getEmptyPlaceholder() }}</span>
            </div>
          </template>
        </Column>
        <Column />
      </DataTable>
    </template>
  </section>
</template>

<style scoped lang="scss">
.autoplan-results {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: var(--space-2);
  min-height: 0;
}

.conflict-tags {
  display: flex;
  gap: var(--space-1);
  white-space: nowrap;
}
</style>
