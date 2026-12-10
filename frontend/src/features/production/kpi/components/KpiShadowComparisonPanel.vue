<script setup lang="ts">
// The latest shadow run: the new engine dated the same orders as the current
// scheduler, without saving its dates, once without people and once with
// them, and this sets the three side by side. The people rows show once a
// crew exists. It shows while the shadow comparison is on, or while a run is
// on record, and carries the experimental mark like everything the engine
// produces.
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import { formatISODateTime } from '@/core/utils/dates'
import { formatDecimal } from '@/core/utils/numbers'
import EmptyState from '@/shared/components/EmptyState.vue'
import SectionCard from '@/shared/components/resource-view/SectionCard.vue'

import type { ShadowComparisonResponse, ShadowScoreResponse } from '../types/shadowComparison'

const props = defineProps<{
  comparison: ShadowComparisonResponse | null
}>()

const { t } = useI18n()

const shown = computed(
  () => !!props.comparison && (props.comparison.mode === 'shadow' || !!props.comparison.latest),
)
const run = computed(() => props.comparison?.latest ?? null)

type ScoreKey = keyof ShadowScoreResponse
const scoreKeys: ScoreKey[] = ['late_orders', 'late_lot_days', 'undated_orders', 'overlaps', 'violations']
const peopleKeys: ScoreKey[] = [
  'people_overload_minutes',
  'people_overloaded_orders',
  'people_waiting_orders',
  'no_crew_hours_orders',
]
// A run before the engine dated with people has no third column.
const withPeople = computed(
  () => !!run.value && (!!run.value.engine_with_people || !!run.value.failure_with_people),
)
const countsPeople = computed(() => run.value?.walk.people_overload_minutes != null)
const scoreRows = computed(() =>
  [...scoreKeys, ...(countsPeople.value ? peopleKeys : [])].map((key) => ({
    key,
    walk: run.value?.walk[key] ?? null,
    engine: run.value?.engine ? run.value.engine[key] : null,
    people: run.value?.engine_with_people ? run.value.engine_with_people[key] : null,
  })),
)

function cell(key: ScoreKey, value: number | null | undefined): string {
  if (key === 'people_overload_minutes' && value != null) return hours(value)
  return formatDecimal(value)
}

function hours(minutes: number): string {
  return formatDecimal(Math.round((minutes / 60) * 10) / 10)
}
</script>

<template>
  <SectionCard v-if="shown" :title="t('productionKpi.shadow.title')" flush fill>
    <template #title-end>
      <Tag :value="t('productionKpi.shadow.experimental')" severity="warn" />
      <i
        class="mdi mdi-information-outline kpi-panel-info"
        aria-hidden="true"
        v-tooltip.top="t('productionKpi.definitions.shadow')"
      />
    </template>
    <EmptyState v-if="!run" :message="t('productionKpi.shadow.empty')" />
    <div v-else class="shadow-panel">
      <span class="shadow-muted" data-testid="shadow-run">{{
        t('productionKpi.shadow.run', {
          when: formatISODateTime(run.created),
          trigger: t(`productionKpi.shadow.triggers.${run.trigger}`),
          orders: run.orders,
          ms: run.run_time_ms,
        })
      }}</span>
      <span v-if="comparison?.mode !== 'shadow'" class="shadow-muted">{{
        t('productionKpi.shadow.off')
      }}</span>
      <span v-if="run.failure" class="shadow-failure" data-testid="shadow-failure">{{
        t(`productionKpi.shadow.failure.${run.failure.kind}`, { count: run.failure.order_ids.length })
      }}</span>
      <span
        v-if="run.failure_with_people"
        class="shadow-failure"
        data-testid="shadow-failure-people"
        >{{
          t('productionKpi.shadow.withPeople', {
            text: t(`productionKpi.shadow.failure.${run.failure_with_people.kind}`, {
              count: run.failure_with_people.order_ids.length,
            }),
          })
        }}</span
      >
      <template v-if="run.comparison">
        <span class="shadow-headline" data-testid="shadow-moved">{{
          run.comparison.moved === 0
            ? t('productionKpi.shadow.same', { orders: run.comparison.orders })
            : t('productionKpi.shadow.moved', {
                moved: run.comparison.moved,
                orders: run.comparison.orders,
              })
        }}</span>
        <span v-if="run.comparison.moved > 0" class="shadow-muted" data-testid="shadow-shifts">{{
          t('productionKpi.shadow.shifts', {
            earlier: run.comparison.started_earlier,
            later: run.comparison.started_later,
            largest: hours(run.comparison.largest_shift_minutes),
            lotsEarlier: run.comparison.lots_finishing_earlier,
            lotsLater: run.comparison.lots_finishing_later,
          })
        }}</span>
      </template>
      <template v-if="run.comparison_with_people">
        <span class="shadow-headline" data-testid="shadow-moved-people">{{
          t('productionKpi.shadow.withPeople', {
            text:
              run.comparison_with_people.moved === 0
                ? t('productionKpi.shadow.same', { orders: run.comparison_with_people.orders })
                : t('productionKpi.shadow.moved', {
                    moved: run.comparison_with_people.moved,
                    orders: run.comparison_with_people.orders,
                  }),
          })
        }}</span>
        <span
          v-if="run.comparison_with_people.moved > 0"
          class="shadow-muted"
          data-testid="shadow-shifts-people"
          >{{
            t('productionKpi.shadow.shifts', {
              earlier: run.comparison_with_people.started_earlier,
              later: run.comparison_with_people.started_later,
              largest: hours(run.comparison_with_people.largest_shift_minutes),
              lotsEarlier: run.comparison_with_people.lots_finishing_earlier,
              lotsLater: run.comparison_with_people.lots_finishing_later,
            })
          }}</span
        >
      </template>
      <DataTable :value="scoreRows" size="small" data-key="key">
        <Column :header="t('productionKpi.shadow.columns.term')">
          <template #body="{ data }">{{ t(`productionKpi.shadow.terms.${data.key}`) }}</template>
        </Column>
        <Column :header="t('productionKpi.shadow.columns.current')">
          <template #body="{ data }">{{ cell(data.key, data.walk) }}</template>
        </Column>
        <Column :header="t('productionKpi.shadow.columns.engine')">
          <template #body="{ data }">{{ cell(data.key, data.engine) }}</template>
        </Column>
        <Column v-if="withPeople" :header="t('productionKpi.shadow.columns.engineWithPeople')">
          <template #body="{ data }">{{ cell(data.key, data.people) }}</template>
        </Column>
      </DataTable>
    </div>
  </SectionCard>
</template>

<style scoped lang="scss">
.kpi-panel-info {
  color: var(--p-text-muted-color);
  cursor: help;
}

.shadow-panel {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  padding-top: var(--space-2);
  overflow: auto;

  > span {
    padding: 0 var(--space-3);
  }
}

.shadow-headline {
  font-size: var(--font-size-sm);
  font-weight: 500;
}

.shadow-muted {
  font-size: var(--font-size-sm);
  color: var(--p-text-muted-color);
}

.shadow-failure {
  font-size: var(--font-size-sm);
  color: var(--p-message-warn-color, var(--p-text-color));
}
</style>
