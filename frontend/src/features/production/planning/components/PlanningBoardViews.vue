<script setup lang="ts">
// The views bar of the planning board: Sync with the date range the board
// shows, Lanes, which switches single lanes on and off, Show Stale, which
// shows only the resources whose commitment runs out, Highlight, which picks
// the orders by project, customer, lot, item, priority or conflict, and Clear.
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import ViewsBar from '@/shared/components/resource-view/ViewsBar.vue'
import ProjectSelect from '@/shared/components/project/ProjectSelect.vue'
import { CustomerSelect } from '@/features/customers'
import { MadeItemSelect } from '@/features/made-items'
import LotSelect from '../../lots/components/LotSelect.vue'
import { LOT_PRIORITIES } from '../../utils/lotStatus'
import { conflictLabelKey, conflictSeverity } from '../../utils/productionOrderConflicts'
import { isHighlighting } from '../../stores/planningBoardStore'

import type { BoardLane } from '../utils/planningBoardLanes'
import type { BoardHighlight } from '../../stores/planningBoardStore'
import type { ScheduleConflict } from '../../types/productionOrdersResponse'

defineProps<{
  // Every lane the board can show, hidden ones included.
  lanes: BoardLane[]
  // How many resources have a stale commitment.
  staleCount: number
  // After how many working days without a commit a resource is stale.
  staleAfterDays: number | null
  syncing: boolean
  hasActiveFilters: boolean
}>()

const emit = defineEmits<{
  sync: []
  clear: []
}>()

// The picker yields one date while half picked and null after its Clear.
const range = defineModel<(Date | null)[] | null>('range', { required: true })
const hidden = defineModel<string[]>('hidden', { required: true })
const staleOnly = defineModel<boolean>('staleOnly', { required: true })
const highlight = defineModel<BoardHighlight>('highlight', { required: true })

const { t } = useI18n()
const lanesPopover = ref()
const highlightPopover = ref()
const highlighting = computed(() => isHighlighting(highlight.value))

const priorityOptions = computed(() =>
  LOT_PRIORITIES.map((priority) => ({ label: t(`production.lots.priority.${priority}`), value: priority })),
)
const conflictOptions = computed(() =>
  (Object.keys(conflictSeverity) as ScheduleConflict[]).map((conflict) => ({
    label: t(conflictLabelKey(conflict)),
    value: conflict,
  })),
)

function pick<K extends keyof BoardHighlight>(key: K, value: BoardHighlight[K] | undefined): void {
  highlight.value = { ...highlight.value, [key]: value ?? null }
}

function laneName(lane: BoardLane): string {
  if (lane.kind === 'crews') return t('productionPlanning.board.crews')
  if (lane.kind === 'external') return t('productionPlanning.board.external')
  return lane.name
}

function setShown(key: string, shown: boolean): void {
  hidden.value = shown ? hidden.value.filter((k) => k !== key) : [...hidden.value, key]
}
</script>

<template>
  <ViewsBar
    id-prefix="planning-board"
    hide-views-toggle
    :syncing="syncing"
    :has-active-filters="hasActiveFilters"
    @sync="emit('sync')"
    @clear="emit('clear')"
  >
    <template #start-extra>
      <DatePicker
        v-model="range"
        selection-mode="range"
        show-button-bar
        :aria-label="t('productionPlanning.board.views.range')"
        :placeholder="t('productionPlanning.board.views.range')"
        data-testid="planning-range"
      />
    </template>
    <template #extra>
      <Button
        :label="t('productionPlanning.board.views.lanes')"
        icon="mdi mdi-view-sequential-outline"
        severity="contrast"
        :text="hidden.length === 0"
        data-testid="planning-lanes"
        @click="lanesPopover.toggle($event)"
      />
      <Button
        :label="t('productionPlanning.board.views.stale')"
        icon="mdi mdi-calendar-alert"
        severity="contrast"
        :text="!staleOnly"
        :badge="String(staleCount)"
        :badge-severity="staleCount > 0 ? 'danger' : 'secondary'"
        :disabled="staleCount === 0 && !staleOnly"
        v-tooltip.bottom="staleAfterDays === null ? null : t('productionPlanning.board.views.staleTooltip', { days: staleAfterDays })"
        data-testid="planning-stale"
        @click="staleOnly = !staleOnly"
      />
      <Divider layout="vertical" />
      <Button
        :label="t('productionPlanning.board.views.highlight')"
        icon="mdi mdi-marker"
        severity="contrast"
        :text="!highlighting"
        data-testid="planning-highlight"
        @click="highlightPopover.toggle($event)"
      />
    </template>
  </ViewsBar>

  <Popover ref="highlightPopover">
    <div class="highlight-fields" data-testid="planning-highlight-fields">
      <div class="highlight-field">
        <label for="planning-highlight-project">{{ t('productionPlanning.board.views.project') }}</label>
        <ProjectSelect
          input-id="planning-highlight-project"
          :model-value="highlight.project"
          @update:model-value="pick('project', $event)"
        />
      </div>
      <div class="highlight-field">
        <label for="planning-highlight-customer">{{ t('productionPlanning.board.views.customer') }}</label>
        <CustomerSelect
          input-id="planning-highlight-customer"
          :model-value="highlight.customer"
          @update:model-value="pick('customer', $event)"
        />
      </div>
      <div class="highlight-field">
        <label for="planning-highlight-lot">{{ t('productionPlanning.board.views.lot') }}</label>
        <LotSelect
          input-id="planning-highlight-lot"
          :model-value="highlight.lot"
          @update:model-value="pick('lot', $event)"
        />
      </div>
      <div class="highlight-field">
        <label for="planning-highlight-item">{{ t('productionPlanning.board.views.item') }}</label>
        <MadeItemSelect
          input-id="planning-highlight-item"
          fluid
          :model-value="highlight.item"
          @update:model-value="pick('item', $event)"
        />
      </div>
      <div class="highlight-field">
        <label id="planning-highlight-priority-label" for="planning-highlight-priority">{{ t('productionPlanning.board.views.priority') }}</label>
        <Select
          input-id="planning-highlight-priority"
          aria-labelledby="planning-highlight-priority-label"
          :model-value="highlight.priority"
          :options="priorityOptions"
          option-label="label"
          option-value="value"
          show-clear
          fluid
          @update:model-value="pick('priority', $event)"
        />
      </div>
      <div class="highlight-field">
        <label id="planning-highlight-conflict-label" for="planning-highlight-conflict">{{ t('productionPlanning.board.views.conflict') }}</label>
        <Select
          input-id="planning-highlight-conflict"
          aria-labelledby="planning-highlight-conflict-label"
          :model-value="highlight.conflict"
          :options="conflictOptions"
          option-label="label"
          option-value="value"
          show-clear
          filter
          fluid
          @update:model-value="pick('conflict', $event)"
        />
      </div>
    </div>
  </Popover>

  <Popover ref="lanesPopover">
    <div class="lane-toggles" data-testid="planning-lane-toggles">
      <div
        v-for="lane in lanes"
        :key="lane.key"
        class="lane-toggle"
        :class="{ 'lane-toggle--member': lane.kind === 'member' }"
      >
        <ToggleSwitch
          :input-id="`planning-lane-toggle-${lane.key}`"
          :model-value="!hidden.includes(lane.key)"
          :data-testid="`planning-lane-toggle-${lane.key}`"
          @update:model-value="setShown(lane.key, $event)"
        />
        <label :for="`planning-lane-toggle-${lane.key}`">{{ laneName(lane) }}</label>
      </div>
    </div>
  </Popover>
</template>

<style scoped lang="scss">
.lane-toggles {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  max-height: 60vh;
  overflow-y: auto;
}

.lane-toggle {
  display: flex;
  align-items: center;
  gap: var(--space-2);

  label {
    cursor: pointer;
  }
}

.highlight-fields {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--space-3);
  width: 36rem;
}

.highlight-field {
  display: flex;
  flex-direction: column;
  gap: var(--space-1);
  min-width: 0;
  font-size: var(--font-size-sm);
}

.lane-toggle--member {
  padding-left: var(--space-4);
}
</style>
