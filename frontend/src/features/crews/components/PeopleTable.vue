<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { storeToRefs } from 'pinia'

import { useAppToast } from '@/core/composables/useAppToast'
import { usePermissions } from '@/core/composables/usePermissions'
import { API_MAX_PAGE_SIZE } from '@/core/constants/table'
import { LiveResource } from '@/core/realtime/resources'
import { useLiveRefresh } from '@/core/realtime/useLiveRefresh'
import { useCurrentUserStore } from '@/core/stores/currentUserStore'
import { useLayoutStore } from '@/core/stores/layoutStore'
import { extractApiError } from '@/core/utils/errors'
import EmptyState from '@/shared/components/EmptyState.vue'

import { getCrews } from '../api/crews'
import { getPeople } from '../api/people'
import { getShifts } from '../api/shifts'
import { canChangePresence } from '../utils/crewRights'
import PersonAbsencesDialog from './PersonAbsencesDialog.vue'
import PersonPlanningDialog from './PersonPlanningDialog.vue'
import PersonShiftExceptionsDialog from './PersonShiftExceptionsDialog.vue'

import type { CrewResponse, PersonResponse, ShiftResponse } from '../types/crewTypes'

const { t } = useI18n()
const toast = useAppToast()
const { hasPermission } = usePermissions()
const currentUser = useCurrentUserStore()
const { isTableGridlinesEnabled, isTableStripedEnabled } = storeToRefs(useLayoutStore())

const people = ref<PersonResponse[]>([])
const crews = ref<CrewResponse[]>([])
const shifts = ref<ShiftResponse[]>([])
const loading = ref(false)

async function load(): Promise<void> {
  loading.value = true
  try {
    const [personList, crewPage, shiftPage] = await Promise.all([
      getPeople(),
      getCrews({ limit: API_MAX_PAGE_SIZE }),
      getShifts({ limit: API_MAX_PAGE_SIZE, include_archived: true }),
    ])
    people.value = personList
    crews.value = crewPage.items
    shifts.value = shiftPage.items
  } catch (e) {
    toast.error(extractApiError(e) ?? t('crews.people.errors.unknown'))
  } finally {
    loading.value = false
  }
}

onMounted(load)
useLiveRefresh([LiveResource.CREW_PEOPLE, LiveResource.CREWS, LiveResource.SHIFTS], load)

defineExpose({ refresh: load })

const shiftsById = computed(() => new Map(shifts.value.map((s) => [s.id, s])))
const crewsById = computed(() => new Map(crews.value.map((c) => [c.id, c])))

function shiftName(person: PersonResponse): string {
  const shift = person.default_shift_id ? shiftsById.value.get(person.default_shift_id) : null
  return shift?.name ?? t('crews.people.noShift')
}

function crewNames(person: PersonResponse): string[] {
  return person.crew_ids.map((id) => crewsById.value.get(id)?.name ?? `#${id}`)
}

function mayChangePresence(person: PersonResponse): boolean {
  return canChangePresence(hasPermission, person, currentUser.user?.id, crews.value)
}

const selected = ref<PersonResponse | null>(null)
const showPlanning = ref(false)
const showAbsences = ref(false)
const showShiftExceptions = ref(false)

function openPlanning(person: PersonResponse): void {
  selected.value = person
  showPlanning.value = true
}

function openAbsences(person: PersonResponse): void {
  selected.value = person
  showAbsences.value = true
}

function openShiftExceptions(person: PersonResponse): void {
  selected.value = person
  showShiftExceptions.value = true
}

function onSaved(saved: PersonResponse): void {
  people.value = people.value.map((p) => (p.user_id === saved.user_id ? saved : p))
}
</script>

<template>
  <DataTable
    :value="people"
    :loading="loading"
    data-key="user_id"
    scrollable
    scroll-height="flex"
    size="small"
    :show-gridlines="isTableGridlinesEnabled"
    :striped-rows="isTableStripedEnabled"
  >
    <Column :header="t('crews.people.columns.actions')" class="column-fit">
      <template #body="{ data }">
        <div class="row-actions">
          <Button
            icon="mdi mdi-pencil"
            size="small"
            severity="secondary"
            text
            v-tooltip.top.focus="t('crews.people.editPlanning')"
            :aria-label="t('crews.people.editPlanning')"
            @click="openPlanning(data as PersonResponse)"
          />
          <Button
            icon="mdi mdi-calendar-remove-outline"
            size="small"
            severity="secondary"
            text
            v-tooltip.top.focus="t('crews.people.absences')"
            :aria-label="t('crews.people.absences')"
            @click="openAbsences(data as PersonResponse)"
          />
          <Button
            icon="mdi mdi-calendar-clock-outline"
            size="small"
            severity="secondary"
            text
            v-tooltip.top.focus="t('crews.people.shiftExceptions')"
            :aria-label="t('crews.people.shiftExceptions')"
            @click="openShiftExceptions(data as PersonResponse)"
          />
        </div>
      </template>
    </Column>
    <Column field="full_name" :header="t('crews.people.columns.name')" style="min-width: 12rem" />
    <Column :header="t('crews.people.columns.crews')" style="min-width: 12rem">
      <template #body="{ data }">
        <div class="tags">
          <Tag v-for="name in crewNames(data as PersonResponse)" :key="name" :value="name" />
        </div>
      </template>
    </Column>
    <Column :header="t('crews.people.columns.shift')" style="min-width: 10rem">
      <template #body="{ data }">
        <span :class="{ 'text-muted': !(data as PersonResponse).default_shift_id }">{{
          shiftName(data as PersonResponse)
        }}</span>
      </template>
    </Column>
    <Column :header="t('crews.people.columns.maxDaily')" style="width: 10rem">
      <template #body="{ data }">
        <span v-if="(data as PersonResponse).max_daily_minutes != null">{{
          t('crews.people.minutes', { minutes: (data as PersonResponse).max_daily_minutes })
        }}</span>
        <span v-else class="text-muted">{{ t('crews.people.noLimit') }}</span>
      </template>
    </Column>
    <Column :header="t('crews.people.columns.share')" style="width: 10rem">
      <template #body="{ data }">{{
        t('crews.people.percent', { value: (data as PersonResponse).plannable_share })
      }}</template>
    </Column>
    <Column style="width: 100%" />

    <template #empty>
      <EmptyState :message="t('crews.people.table.empty')" />
    </template>
  </DataTable>

  <PersonPlanningDialog
    v-model:visible="showPlanning"
    :person="selected"
    :shifts="shifts"
    :crews="crews"
    @saved="onSaved"
  />
  <PersonAbsencesDialog
    v-model:visible="showAbsences"
    :person="selected"
    :can-edit="!!selected && mayChangePresence(selected)"
  />
  <PersonShiftExceptionsDialog
    v-model:visible="showShiftExceptions"
    :person="selected"
    :shifts="shifts"
    :can-edit="!!selected && mayChangePresence(selected)"
  />
</template>

<style scoped lang="scss">
.tags {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-1);
}
</style>
