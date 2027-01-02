<script setup lang="ts">
import { computed, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { storeToRefs } from 'pinia'

import { TABLE_ROWS_PER_PAGE_OPTIONS } from '@/core/constants/table'
import { usePermissions } from '@/core/composables/usePermissions'
import { Permission } from '@/core/auth/permissions'
import { useLayoutStore } from '@/core/stores/layoutStore'
import { watchLoadingBar } from '@/core/composables/useLoadingBar'
import { useServerTable } from '@/core/composables/useServerTable'
import { LiveResource } from '@/core/realtime/resources'
import { useLiveRefresh } from '@/core/realtime/useLiveRefresh'
import { getEmptyPlaceholder } from '@/core/utils/emptyValue'
import EmptyState from '@/shared/components/EmptyState.vue'
import { useManagementResourceActions } from '@/shared/composables/useManagementResourceActions'
import { useMissingPermission } from '@/shared/composables/useMissingPermission'
import { useRowDragReorder } from '@/shared/composables/useRowDragReorder'

import { useShiftsStore } from '../stores/shiftsStore'
import { formatHours } from '@/shared/utils/formatHours'

import type { ShiftResponse } from '../types/crewTypes'

const emit = defineEmits<{
  edit: [shift: ShiftResponse]
}>()

const { t } = useI18n()
const { hasPermission } = usePermissions()
const { isTableGridlinesEnabled, isTableStripedEnabled } = storeToRefs(useLayoutStore())

const store = useShiftsStore()
const { search, showActions, showArchived } = storeToRefs(store)
watchLoadingBar(() => store.loading)

const canManage = computed(() => hasPermission(Permission.WRITE_CREWS))
const { missing } = useMissingPermission()
// Why a row's buttons are disabled, shown as the tooltip around them.
const manageBlocked = computed(() => missing(Permission.WRITE_CREWS) || undefined)

const showDragHandle = computed(() => canManage.value && store.manualOrder)
const { handlePt, onRowReorder } = useRowDragReorder(
  () => store.tableItems,
  (id, target, page) => store.place(id, target, page),
)

const { first, rows, fetchItems, resetAndFetchDebounced, resetAndFetch, onPage } = useServerTable({
  fetchParams: ({ first, rows }) => ({ skip: first, limit: rows }),
  fetch: (params) => store.refreshTable(params),
})

watch(search, resetAndFetchDebounced)
watch(showArchived, resetAndFetch)
watch(
  () => store.refreshTrigger,
  () => fetchItems(),
)
useLiveRefresh([LiveResource.SHIFTS], () => fetchItems())

defineExpose({ refresh: fetchItems })

const {
  cm,
  contextMenuTarget: contextMenuItem,
  contextMenuItems,
  onRowContextMenu,
  onDelete: onArchive,
  onRestore,
} = useManagementResourceActions<ShiftResponse>(store, {
  i18nPrefix: 'crews.shifts',
  entityLabel: (shift) => shift.name,
  deletePermission: Permission.WRITE_CREWS,
  archivable: { isArchived: (shift) => shift.archived },
  showDetailItem: false,
  extraItems: (shift) => [
    {
      label: t('crews.shifts.edit'),
      icon: 'mdi mdi-pencil',
      disabled: !canManage.value,
      command: () => emit('edit', shift),
    },
  ],
})
</script>

<template>
  <DataTable
    :value="store.tableItems"
    data-key="id"
    lazy
    paginator
    :total-records="store.total"
    :first="first"
    :rows="rows"
    :rows-per-page-options="TABLE_ROWS_PER_PAGE_OPTIONS"
    @page="onPage"
    scrollable
    scroll-height="flex"
    size="small"
    :show-gridlines="isTableGridlinesEnabled"
    :striped-rows="isTableStripedEnabled"
    resizable-columns
    column-resize-mode="fit"
    v-model:context-menu-selection="contextMenuItem"
    @row-reorder="onRowReorder"
    @row-contextmenu="onRowContextMenu"
  >
    <Column
      v-if="showDragHandle"
      row-reorder
      row-reorder-icon="mdi mdi-drag-vertical"
      :pt="handlePt"
      class="column-fit"
    />
    <Column v-if="showActions" :header="t('crews.shifts.columns.actions')" class="column-fit">
      <template #body="{ data }">
        <div class="row-actions">
          <span v-tooltip.top="manageBlocked">
            <Button
              icon="mdi mdi-pencil"
              size="small"
              severity="secondary"
              text
              :disabled="!canManage"
              v-tooltip.top.focus="t('crews.shifts.edit')"
              :aria-label="t('crews.shifts.edit')"
              @click="emit('edit', data as ShiftResponse)"
            />
          </span>
          <span v-if="(data as ShiftResponse).archived" v-tooltip.top="manageBlocked">
            <Button
              icon="mdi mdi-archive-arrow-up-outline"
              size="small"
              severity="secondary"
              text
              :disabled="!canManage"
              v-tooltip.top.focus="t('common.restore')"
              :aria-label="t('common.restore')"
              @click="onRestore(data as ShiftResponse)"
            />
          </span>
          <span v-else v-tooltip.top="manageBlocked">
            <Button
              icon="mdi mdi-archive-outline"
              size="small"
              severity="danger"
              text
              :disabled="!canManage"
              v-tooltip.top.focus="t('common.archive')"
              :aria-label="t('common.archive')"
              @click="onArchive(data as ShiftResponse)"
            />
          </span>
        </div>
      </template>
    </Column>
    <Column header="#" header-style="width: 3rem" body-class="row-number">
      <template #body="{ index }">{{ first + index + 1 }}</template>
    </Column>
    <Column field="name" :header="t('crews.shifts.columns.name')" style="min-width: 10rem" />
    <Column :header="t('crews.shifts.columns.hours')" style="width: 10rem">
      <template #body="{ data }">{{ formatHours((data as ShiftResponse).weekly_minutes) }}</template>
    </Column>
    <Column v-if="showArchived" :header="t('common.archivedTag')" style="width: 8rem">
      <template #body="{ data }">
        <Tag
          v-if="(data as ShiftResponse).archived"
          :value="t('common.archivedTag')"
          severity="warn"
          icon="mdi mdi-archive-outline"
          v-tooltip.top="t('common.archivedTagTooltip')"
        />
        <span v-else class="text-muted">{{ getEmptyPlaceholder() }}</span>
      </template>
    </Column>
    <Column :header="t('crews.shifts.columns.note')" style="min-width: 10rem">
      <template #body="{ data }">
        <span v-if="(data as ShiftResponse).note">{{ (data as ShiftResponse).note }}</span>
        <span v-else class="text-muted">{{ getEmptyPlaceholder() }}</span>
      </template>
    </Column>
    <Column style="width: 100%" />

    <template #empty>
      <EmptyState :message="t('crews.shifts.table.empty')" />
    </template>
  </DataTable>

  <ContextMenu ref="cm" :model="contextMenuItems" @hide="contextMenuItem = null" />
</template>
