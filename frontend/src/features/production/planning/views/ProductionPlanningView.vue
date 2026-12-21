<script setup lang="ts">
// The planning board: every machine, pool, the manual work, the crews over
// their hours and the external work over the working days of a date range,
// four weeks from today unless another is picked, with the committed days
// first. Auto-Plan and extending the commitment sit in its controls bar, the
// range and the lanes shown in its views bar.
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { storeToRefs } from 'pinia'

import { addDays, formatISODate, startOfDay, toDateKey, todayStart } from '@/core/utils/dates'
import { useErrorToast } from '@/core/composables/useErrorToast'
import { watchLoadingBar } from '@/core/composables/useLoadingBar'
import { useLiveRefresh } from '@/core/realtime/useLiveRefresh'
import { LiveResource } from '@/core/realtime/resources'
import { useLocaleFormat } from '@/core/i18n/composables/useLocaleFormat'
import PageLayout from '@/shared/components/resource-view/PageLayout.vue'
import InfoBar from '@/shared/components/resource-view/InfoBar.vue'
import { useProductionQueueStore } from '../../stores/productionQueueStore'
import { useProductionLotsStore } from '../../stores/productionLotsStore'
import { defaultPlanningRange, usePlanningBoardStore } from '../../stores/planningBoardStore'
import { useProductionSchedule } from '../../composables/useProductionSchedule'
import { buildPlanningLanes, externalSteps } from '../utils/planningBoardLanes'
import PlanningBoard from '../components/PlanningBoard.vue'
import PlanningBoardControls from '../components/PlanningBoardControls.vue'
import PlanningBoardViews from '../components/PlanningBoardViews.vue'
import MachineOrdersDialog from '../components/MachineOrdersDialog.vue'

import type { BoardLane } from '../utils/planningBoardLanes'
import type { DayRange } from '../../stores/planningBoardStore'
import type { ScheduleBoardOrderResponse, ScheduleBoardResponse } from '../../types/scheduleBoardResponse'

const EMPTY_BOARD: ScheduleBoardResponse = {
  machines: [],
  pools: [],
  unassigned: [],
  stale_since: null,
  crew_load: null,
  engine_failed: false,
}

const { t } = useI18n()
const { withErrorToast, toastOnError } = useErrorToast()
const { formatDateTime } = useLocaleFormat()
const queueStore = useProductionQueueStore()
const lotsStore = useProductionLotsStore()
const store = usePlanningBoardStore()
const { overview, hiddenLanes, hasActiveFilters } = storeToRefs(store)
const { lotsById, orderedDateByPositionId } = useProductionSchedule()

const board = computed(() => store.board ?? EMPTY_BOARD)

// Only a load the user waits for shows the loading bar: not a live refresh,
// and not the one that brings a board from an earlier visit up to date.
const loading = ref(false)
watchLoadingBar(loading)

function reload({ quiet = false } = {}): void {
  if (!quiet) loading.value = true
  void withErrorToast(store.load, { summary: t('productionPlanning.loadError') }).finally(() => {
    if (!quiet) loading.value = false
  })
}

function toDates(range: DayRange): Date[] {
  return [new Date(`${range.from}T00:00:00`), new Date(`${range.to}T00:00:00`)]
}

// The picker's model, which holds one date while half picked and null after
// its Clear. Only a whole range reaches the store.
const range = ref<(Date | null)[] | null>(toDates(store.pickedRange ?? defaultPlanningRange()))

watch(range, (picked) => {
  const [from, to] = picked ?? []
  if (!from || !to) return
  if (store.pickRange({ from: toDateKey(startOfDay(from)), to: toDateKey(startOfDay(to)) })) reload()
})

function clearViews(): void {
  store.clearViews()
  range.value = toDates(defaultPlanningRange())
  reload()
}

function sync(): void {
  reload()
  queueStore.refreshLive({ orders: true }).catch(() => {})
}

onMounted(() => {
  reload({ quiet: store.board !== null })
  // The external lane reads the lots of the open orders.
  queueStore.fetchAll().catch(toastOnError())
})

useLiveRefresh(
  [
    LiveResource.PRODUCTION_MACHINES,
    LiveResource.MACHINE_POOLS,
    LiveResource.PRODUCTION_ORDERS,
    LiveResource.PRODUCTION_LOTS,
    LiveResource.CREWS,
    LiveResource.SHIFTS,
    LiveResource.CREW_PEOPLE,
  ],
  store.load,
)

// A new or finished order changes which lots the external lane reads.
useLiveRefresh([LiveResource.PRODUCTION_ORDERS, LiveResource.PRODUCTION_LOTS], () =>
  queueStore.refreshLive({ orders: true }),
)

function onApplied(): void {
  reload()
  lotsStore.triggerRefresh()
}

// The days of the loaded range some machine works, else its weekdays when
// there is no machine.
const days = computed<string[]>(() => {
  const working = new Set<string>()
  for (const machine of board.value.machines) {
    for (const day of machine.capacity) {
      if (day.available_minutes > 0) working.add(day.date)
    }
  }
  if (working.size > 0) return [...working].sort()
  const weekdays: string[] = []
  const loaded = store.loadedRange ?? defaultPlanningRange()
  const last = new Date(`${loaded.to}T00:00:00`)
  for (let day = new Date(`${loaded.from}T00:00:00`); day <= last; day = addDays(day, 1)) {
    if (day.getDay() !== 0 && day.getDay() !== 6) weekdays.push(toDateKey(day))
  }
  return weekdays
})

const allLanes = computed<BoardLane[]>(() =>
  buildPlanningLanes({
    board: board.value,
    days: days.value,
    today: toDateKey(todayStart()),
    external: externalSteps([...lotsById.value.values()], orderedDateByPositionId.value),
    manualName: t('productionPlanning.noAssignment'),
  }),
)
const lanes = computed(() => allLanes.value.filter((lane) => !hiddenLanes.value.includes(lane.key)))

const machineNamesById = computed<Record<number, string>>(() =>
  Object.fromEntries(board.value.machines.map((m) => [m.machine_id, m.machine_internal_name])),
)

// The newest commit of any resource.
const lastCommit = computed(() =>
  (overview.value?.resources ?? [])
    .map((resource) => resource.last_commit)
    .filter((day): day is string => !!day)
    .sort()
    .at(-1) ?? null,
)
const staleNames = computed(() =>
  (overview.value?.resources ?? [])
    .filter((resource) => resource.stale)
    .map((resource) => resource.name || t('productionPlanning.noAssignment')),
)
const staleSince = computed(() =>
  board.value.stale_since ? formatDateTime(new Date(board.value.stale_since)) : null,
)

const dialogVisible = ref(false)
const dialogName = ref('')
const dialogOrders = ref<ScheduleBoardOrderResponse[]>([])

function openLane(lane: BoardLane): void {
  dialogName.value = lane.name
  dialogOrders.value = lane.orders ?? []
  dialogVisible.value = true
}
</script>

<template>
  <PageLayout :card="false" data-class="planning-view-data">
    <template #info>
      <InfoBar>
        <template v-if="overview">
          <span class="info-field" data-testid="planning-committed-through">
            <i class="mdi mdi-calendar-check" aria-hidden="true" />
            <span>{{ t('productionPlanning.board.committedThrough', { date: formatISODate(overview.committed_through) }) }}</span>
            <span class="info-muted">
              {{ t('productionPlanning.board.horizon', { days: overview.horizon_working_days }) }}
            </span>
          </span>
          <span class="info-sep" />
          <span class="info-muted">
            {{
              lastCommit
                ? t('productionPlanning.board.lastCommit', { date: formatISODate(lastCommit) })
                : t('productionPlanning.board.noCommit')
            }}
          </span>
          <template v-if="staleNames.length > 0">
            <span class="info-sep" />
            <Tag
              severity="danger"
              :value="t('productionPlanning.board.stale', staleNames.length)"
              v-tooltip.bottom="t('productionPlanning.board.staleTooltip', { names: staleNames.join(', ') })"
              data-testid="planning-stale"
            />
          </template>
        </template>
      </InfoBar>
    </template>
    <template #controls>
      <PlanningBoardControls @applied="onApplied" />
    </template>
    <template #views>
      <PlanningBoardViews
        v-model:range="range"
        v-model:hidden="hiddenLanes"
        :lanes="allLanes"
        :syncing="loading"
        :has-active-filters="hasActiveFilters"
        @sync="sync"
        @clear="clearViews"
      />
    </template>

    <div class="planning-column">
      <Message v-if="staleSince" severity="info" :closable="false">
        {{ t('productionSchedule.staleSince', { time: staleSince }) }}
      </Message>
      <Message v-if="board.engine_failed" severity="warn" :closable="false">
        {{ t('productionSchedule.engineFallback') }}
      </Message>
      <div class="card board-card">
        <PlanningBoard
          :lanes="lanes"
          :days="days"
          :committed-through="overview?.committed_through ?? null"
          :machine-names-by-id="machineNamesById"
          @open-lane="openLane"
        />
      </div>
      <div class="legend">
        <span class="legend-item"><span class="swatch swatch--committed" />{{ t('productionPlanning.board.legend.committed') }}</span>
        <span class="legend-item"><span class="swatch swatch--provisional" />{{ t('productionPlanning.board.legend.provisional') }}</span>
        <span class="legend-item"><span class="swatch swatch--late" />{{ t('productionPlanning.board.legend.late') }}</span>
        <span class="legend-item"><span class="swatch swatch--overdue" />{{ t('productionPlanning.board.legend.overdue') }}</span>
        <span class="legend-item"><span class="swatch swatch--crew" />{{ t('productionPlanning.board.legend.crewOver') }}</span>
      </div>
    </div>

    <MachineOrdersDialog
      v-model:visible="dialogVisible"
      :machine-name="dialogName"
      :orders="dialogOrders"
      :machine-names-by-id="machineNamesById"
    />
  </PageLayout>
</template>

<style scoped lang="scss">
:deep(.planning-view-data) {
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.planning-column {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  min-height: 0;
}

.board-card {
  flex: 1;
  min-height: 0;
  overflow: auto;
  // The day headers and lane names stick to the edge of the scrolled area,
  // so a padding would leave a strip where blocks scroll past them.
  padding: 0;
}

.info-field {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2);
}

.info-muted {
  color: var(--p-text-muted-color);
}

.legend {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-4);
  font-size: var(--font-size-sm);
}

.legend-item {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2);
}

.swatch {
  width: 1.75rem;
  height: 0.875rem;
  border-radius: var(--p-content-border-radius);
}

.swatch--committed {
  background: var(--p-primary-color);
}

.swatch--provisional {
  background: color-mix(in srgb, var(--p-primary-color) 12%, transparent);
  border: 1px dashed var(--p-primary-color);
}

.swatch--late {
  background: var(--p-primary-color);
  box-shadow: inset 0 0 0 2px var(--p-red-500);
}

.swatch--overdue {
  background: color-mix(in srgb, var(--p-primary-color) 12%, transparent);
  border-left: 4px solid var(--p-red-500);
}

.swatch--crew {
  background: color-mix(in srgb, var(--p-orange-500) 18%, transparent);
  border: 1px solid var(--p-orange-500);
}
</style>
