<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import { formatISODate, getISOWeek, toLocalDayStart } from '@/core/utils/dates'
import { useLocaleFormat } from '@/core/i18n/composables/useLocaleFormat'
import SectionCard from '@/shared/components/resource-view/SectionCard.vue'
import { HelpButton } from '@/shared/help'
import { loadClass } from '../../utils/capacityUtilization'

import type { CrewLoadResponse, CrewLoadWeekResponse } from '../../types/scheduleBoardResponse'

const props = defineProps<{
  crewLoad: CrewLoadResponse
}>()

const { t } = useI18n()
const { formatNumber } = useLocaleFormat()

interface LoadRow {
  key: string
  kind: 'shift' | 'shop' | 'uncovered'
  // Set on the first row of a crew only, so the crew reads as one block.
  crewName: string | null
  shiftName: string
  byWeek: Map<string, CrewLoadWeekResponse>
  fourWeeks: { demand: number; available: number } | null
}

function byWeek(weeks: CrewLoadWeekResponse[]): Map<string, CrewLoadWeekResponse> {
  return new Map(weeks.map((week) => [week.week_start, week]))
}

const rows = computed<LoadRow[]>(() => {
  const load = props.crewLoad
  const result: LoadRow[] = []
  for (const crew of load.crews) {
    crew.rows.forEach((row, index) => {
      result.push({
        key: `crew-${crew.crew_id}-${row.shift_id ?? 'none'}`,
        kind: 'shift',
        crewName: index === 0 ? crew.crew_name : null,
        shiftName: row.shift_name ?? t('productionSchedule.crewLoad.outsideShifts'),
        byWeek: byWeek(row.weeks),
        fourWeeks:
          index === 0
            ? {
                demand: crew.four_weeks_demand_minutes,
                available: crew.four_weeks_available_minutes,
              }
            : null,
      })
    })
  }
  result.push({
    key: 'shop',
    kind: 'shop',
    crewName: t('productionSchedule.crewLoad.shop'),
    shiftName: t('productionSchedule.crewLoad.allShifts'),
    byWeek: byWeek(load.shop),
    fourWeeks: {
      demand: load.shop_four_weeks_demand_minutes,
      available: load.shop_four_weeks_available_minutes,
    },
  })
  if (load.uncovered.some((week) => week.demand_minutes > 0)) {
    result.push({
      key: 'uncovered',
      kind: 'uncovered',
      crewName: t('productionSchedule.crewLoad.uncovered'),
      shiftName: '',
      byWeek: byWeek(load.uncovered),
      fourWeeks: null,
    })
  }
  return result
})

function hours(minutes: number): string {
  return `${formatNumber(minutes / 60, { minimumFractionDigits: 1, maximumFractionDigits: 1 })}h`
}

function weekLabel(weekStart: string): string {
  return `${t('productionSchedule.weekPrefix')}${getISOWeek(toLocalDayStart(weekStart))}`
}

function cell(row: LoadRow, weekStart: string): CrewLoadWeekResponse | undefined {
  return row.byWeek.get(weekStart)
}

function cellClass(row: LoadRow, week: CrewLoadWeekResponse | undefined): string {
  if (!week || row.kind === 'uncovered') return ''
  return loadClass(week.demand_minutes, week.available_minutes)
}
</script>

<template>
  <SectionCard
    :title="t('productionSchedule.crewLoad.title')"
    :hint="t('productionSchedule.crewLoad.hint')"
    flush
  >
    <template #title-end>
      <HelpButton slug="production/crew-load" size="small" rounded />
    </template>
    <DataTable :value="rows" data-key="key" scrollable size="small" data-testid="crew-load-table">
      <Column
        :header="t('productionSchedule.crewLoad.columns.crew')"
        style="min-width: 10rem"
        frozen
      >
        <template #body="{ data }">
          <strong v-if="(data as LoadRow).crewName">{{ (data as LoadRow).crewName }}</strong>
        </template>
      </Column>
      <Column
        field="shiftName"
        :header="t('productionSchedule.crewLoad.columns.shift')"
        style="min-width: 9rem"
        frozen
      />
      <Column v-for="week in crewLoad.weeks" :key="week" style="min-width: 8rem">
        <template #header>
          <div class="week-header">
            <span>{{ weekLabel(week) }}</span>
            <span class="week-header-date">{{ formatISODate(week) }}</span>
          </div>
        </template>
        <template #body="{ data }">
          <div class="capacity-cell" :class="cellClass(data as LoadRow, cell(data as LoadRow, week))">
            <template v-if="cell(data as LoadRow, week)">
              <template v-if="(data as LoadRow).kind === 'uncovered'">
                {{ hours(cell(data as LoadRow, week)!.demand_minutes) }}
              </template>
              <template v-else>
                {{ hours(cell(data as LoadRow, week)!.demand_minutes) }} /
                {{ hours(cell(data as LoadRow, week)!.available_minutes) }}
              </template>
            </template>
          </div>
        </template>
      </Column>
      <Column :header="t('productionSchedule.crewLoad.columns.fourWeeks')" style="min-width: 9rem">
        <template #body="{ data }">
          <div
            v-if="(data as LoadRow).fourWeeks"
            class="capacity-cell"
            :class="
              loadClass((data as LoadRow).fourWeeks!.demand, (data as LoadRow).fourWeeks!.available)
            "
          >
            {{ hours((data as LoadRow).fourWeeks!.demand) }} /
            {{ hours((data as LoadRow).fourWeeks!.available) }}
          </div>
        </template>
      </Column>
    </DataTable>
    <div class="crew-load-notes">
      <p>{{ t('productionSchedule.crewLoad.notLevelled') }}</p>
      <p v-if="crewLoad.people_without_shift.length > 0" data-testid="people-without-shift">
        {{
          t('productionSchedule.crewLoad.peopleWithoutShift', {
            names: crewLoad.people_without_shift.join(', '),
          })
        }}
      </p>
    </div>
  </SectionCard>
</template>

<style scoped lang="scss">
.week-header {
  display: flex;
  flex-direction: column;
  gap: var(--space-1);
}

.week-header-date {
  color: var(--p-text-muted-color);
  font-weight: normal;
}

.capacity-cell {
  padding: var(--space-1);
  border-radius: 4px;
}

.utilization-normal {
  background-color: color-mix(in srgb, var(--p-green-500) 15%, transparent);
}

.utilization-high {
  background-color: color-mix(in srgb, var(--p-orange-500) 20%, transparent);
}

.utilization-over {
  background-color: color-mix(in srgb, var(--p-red-500) 20%, transparent);
}

.crew-load-notes {
  padding: var(--space-2) var(--space-3);
  color: var(--p-text-muted-color);
  font-size: var(--font-size-sm);

  p {
    margin: 0 0 var(--space-1);
  }
}
</style>
