<script setup lang="ts">
// The views bar of the planning board: Sync, the date range the board shows,
// Lanes, which switches single lanes on and off, and Clear.
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'

import ViewsBar from '@/shared/components/resource-view/ViewsBar.vue'

import type { BoardLane } from '../utils/planningBoardLanes'

defineProps<{
  // Every lane the board can show, hidden ones included.
  lanes: BoardLane[]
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

const { t } = useI18n()
const lanesPopover = ref()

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
      <Button
        :label="t('productionPlanning.board.views.lanes')"
        icon="mdi mdi-view-sequential-outline"
        severity="contrast"
        :text="hidden.length === 0"
        data-testid="planning-lanes"
        @click="lanesPopover.toggle($event)"
      />
    </template>
  </ViewsBar>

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

.lane-toggle--member {
  padding-left: var(--space-4);
}
</style>
