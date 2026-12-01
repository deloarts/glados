<script setup lang="ts">
// Crews, shifts and the people of the crews on one tab: crews and shifts
// share the left column, the people fill the right one. The controls bar
// holds the two creates; everything that acts on one row sits on the row.
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { storeToRefs } from 'pinia'

import { Permission } from '@/core/auth/permissions'
import ControlsBar from '@/shared/components/resource-view/ControlsBar.vue'
import PageLayout from '@/shared/components/resource-view/PageLayout.vue'
import SectionCard from '@/shared/components/resource-view/SectionCard.vue'
import ViewsBar from '@/shared/components/resource-view/ViewsBar.vue'
import { useMissingPermission } from '@/shared/composables/useMissingPermission'
import { HelpButton } from '@/shared/help'

import CrewFormDialog from '../components/CrewFormDialog.vue'
import CrewsTable from '../components/CrewsTable.vue'
import PeopleTable from '../components/PeopleTable.vue'
import ShiftFormDialog from '../components/ShiftFormDialog.vue'
import ShiftsTable from '../components/ShiftsTable.vue'
import { useCrewsStore } from '../stores/crewsStore'
import { useShiftsStore } from '../stores/shiftsStore'

import type { CrewResponse, ShiftResponse } from '../types/crewTypes'

const { t } = useI18n()
const { missing } = useMissingPermission()
const createBlocked = computed(() => missing(Permission.WRITE_CREWS))

const crews = useCrewsStore()
const shifts = useShiftsStore()
const { showArchived, showActions } = storeToRefs(crews)

// The shifts follow the crews' switches from the start.
if (shifts.showActions !== crews.showActions) shifts.toggleShowActions()
if (shifts.showArchived !== crews.showArchived) shifts.toggleShowArchived()

const crewsTable = ref<InstanceType<typeof CrewsTable> | null>(null)
const shiftsTable = ref<InstanceType<typeof ShiftsTable> | null>(null)
const peopleTable = ref<InstanceType<typeof PeopleTable> | null>(null)

const crewDialog = ref(false)
const editingCrew = ref<CrewResponse | null>(null)
const shiftDialog = ref(false)
const editingShift = ref<ShiftResponse | null>(null)

function openCrew(crew: CrewResponse | null): void {
  editingCrew.value = crew
  crewDialog.value = true
}

function openShift(shift: ShiftResponse | null): void {
  editingShift.value = shift
  shiftDialog.value = true
}

/** One switch shows the row actions of crews and shifts alike; the
 * people always show theirs, their only way to be changed. */
function toggleActions(): void {
  crews.toggleShowActions()
  if (shifts.showActions !== crews.showActions) shifts.toggleShowActions()
}

/** One switch shows the archived crews and shifts alike. */
function toggleArchived(): void {
  crews.toggleShowArchived()
  if (shifts.showArchived !== crews.showArchived) shifts.toggleShowArchived()
}

function syncAll(): void {
  crews.triggerRefresh()
  shifts.triggerRefresh()
  void peopleTable.value?.refresh()
}

function onCrewSaved(): void {
  void crewsTable.value?.refresh()
  void peopleTable.value?.refresh()
}

function onShiftSaved(): void {
  void shiftsTable.value?.refresh()
  void peopleTable.value?.refresh()
}
</script>

<template>
  <PageLayout :card="false">
    <template #controls>
      <ControlsBar>
        <template #start>
          <!-- The span carries the tooltip, since a disabled button shows none. -->
          <span v-tooltip="createBlocked || undefined">
            <Button
              :label="t('crews.crews.controls.new')"
              icon="mdi mdi-plus"
              severity="contrast"
              text
              :disabled="!!createBlocked"
              @click="openCrew(null)"
            />
          </span>
          <span v-tooltip="createBlocked || undefined">
            <Button
              :label="t('crews.shifts.controls.new')"
              icon="mdi mdi-plus"
              severity="contrast"
              text
              :disabled="!!createBlocked"
              @click="openShift(null)"
            />
          </span>
        </template>
        <template #handbook>
          <HelpButton rounded />
        </template>
      </ControlsBar>
    </template>
    <template #views>
      <ViewsBar
        id-prefix="crews"
        :show-actions="showActions"
        :has-active-filters="false"
        :show-archived="showArchived"
        @sync="syncAll()"
        @toggle-show-actions="toggleActions()"
        @toggle-show-archived="toggleArchived()"
      />
    </template>

    <div class="crews-view">
      <div class="crews-column">
        <SectionCard :title="t('crews.tabs.crews')" icon="mdi mdi-account-group-outline" flush fill>
          <CrewsTable ref="crewsTable" @edit="openCrew" />
        </SectionCard>
        <SectionCard :title="t('crews.tabs.shifts')" icon="mdi mdi-clock-outline" flush fill>
          <ShiftsTable ref="shiftsTable" @edit="openShift" />
        </SectionCard>
      </div>
      <div class="crews-column">
        <SectionCard :title="t('crews.tabs.people')" icon="mdi mdi-account-clock-outline" flush fill>
          <PeopleTable ref="peopleTable" />
        </SectionCard>
      </div>
    </div>
  </PageLayout>

  <CrewFormDialog v-model:visible="crewDialog" :crew="editingCrew" @saved="onCrewSaved" />
  <ShiftFormDialog v-model:visible="shiftDialog" :shift="editingShift" @saved="onShiftSaved" />
</template>

<style scoped lang="scss">
// Two columns that stack once the tab is too narrow for both, each card
// sharing its column's height and scrolling its table inside.
.crews-view {
  height: 100%;
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 32rem), 1fr));
  gap: var(--space-2);
}

.crews-column {
  min-height: 0;
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
}
</style>
