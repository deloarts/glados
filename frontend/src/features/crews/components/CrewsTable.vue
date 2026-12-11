<script setup lang="ts">
import { computed, onMounted, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { storeToRefs } from 'pinia'

import { TABLE_ROWS_PER_PAGE_OPTIONS } from '@/core/constants/table'
import { usePermissions } from '@/core/composables/usePermissions'
import { Permission } from '@/core/auth/permissions'
import { useCurrentUserStore } from '@/core/stores/currentUserStore'
import { useLayoutStore } from '@/core/stores/layoutStore'
import { watchLoadingBar } from '@/core/composables/useLoadingBar'
import { useServerTable } from '@/core/composables/useServerTable'
import { LiveResource } from '@/core/realtime/resources'
import { useLiveRefresh } from '@/core/realtime/useLiveRefresh'
import { getEmptyPlaceholder } from '@/core/utils/emptyValue'
import { fabricationMethodLabel, useFabricationMethodsStore } from '@/features/fabrication-methods'
import { inspectionMethodLabel, useInspectionMethodsStore } from '@/features/inspection-methods'
import EmptyState from '@/shared/components/EmptyState.vue'
import { useManagementResourceActions } from '@/shared/composables/useManagementResourceActions'
import { useMissingPermission } from '@/shared/composables/useMissingPermission'
import { useRowDragReorder } from '@/shared/composables/useRowDragReorder'

import { useCrewsStore } from '../stores/crewsStore'
import { canChangeMembers } from '../utils/crewRights'

import type { CrewResponse } from '../types/crewTypes'

const emit = defineEmits<{
  edit: [crew: CrewResponse]
}>()

const { t } = useI18n()
const { hasPermission } = usePermissions()
const currentUser = useCurrentUserStore()
const { isTableGridlinesEnabled, isTableStripedEnabled } = storeToRefs(useLayoutStore())

const store = useCrewsStore()
const { search, showActions, showArchived } = storeToRefs(store)
watchLoadingBar(() => store.loading)

const fabricationMethods = useFabricationMethodsStore()
const inspectionMethods = useInspectionMethodsStore()

onMounted(() => {
  if (fabricationMethods.items.length === 0) void fabricationMethods.refresh()
  if (inspectionMethods.items.length === 0) void inspectionMethods.refresh()
})

const canManage = computed(() => hasPermission(Permission.WRITE_CREWS))

/** A lead may open the dialog of the crews they lead to change members. */
function canEdit(crew: CrewResponse): boolean {
  return canChangeMembers(hasPermission, crew, currentUser.user?.id)
}

const { missing } = useMissingPermission()
// Why a row's buttons are disabled, shown as the tooltip around them.
const manageBlocked = computed(() => missing(Permission.WRITE_CREWS) || undefined)
function editBlocked(crew: CrewResponse): string | undefined {
  return canEdit(crew) ? undefined : t('crews.crews.editBlocked')
}

function methodLabels(crew: CrewResponse): string[] {
  return [
    ...crew.fabrication_method_ids.map((id) => {
      const method = fabricationMethods.getById(id)
      return method ? fabricationMethodLabel(method) : `#${id}`
    }),
    ...crew.inspection_method_ids.map((id) => {
      const method = inspectionMethods.getById(id)
      return method ? inspectionMethodLabel(method) : `#${id}`
    }),
  ]
}

// The grip drags a row to a new place in the hand-kept order, shown only to
// users who may reorder and only while the table shows that order.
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
useLiveRefresh([LiveResource.CREWS], () => fetchItems())

defineExpose({ refresh: fetchItems })

const {
  cm,
  contextMenuTarget: contextMenuItem,
  contextMenuItems,
  onRowContextMenu,
  onDelete: onArchive,
  onRestore,
} = useManagementResourceActions<CrewResponse>(store, {
  i18nPrefix: 'crews.crews',
  entityLabel: (crew) => crew.name,
  deletePermission: Permission.WRITE_CREWS,
  archivable: { isArchived: (crew) => crew.archived },
  showDetailItem: false,
  extraItems: (crew) => [
    {
      label: t('crews.crews.edit'),
      icon: 'mdi mdi-pencil',
      disabled: !canEdit(crew),
      command: () => emit('edit', crew),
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
    <Column v-if="showActions" :header="t('crews.crews.columns.actions')" class="column-fit">
      <template #body="{ data }">
        <div class="row-actions">
          <span v-tooltip.top="editBlocked(data as CrewResponse)">
            <Button
              icon="mdi mdi-pencil"
              size="small"
              severity="secondary"
              text
              :disabled="!canEdit(data as CrewResponse)"
              v-tooltip.top.focus="t('crews.crews.edit')"
              :aria-label="t('crews.crews.edit')"
              @click="emit('edit', data as CrewResponse)"
            />
          </span>
          <span v-if="(data as CrewResponse).archived" v-tooltip.top="manageBlocked">
            <Button
              icon="mdi mdi-archive-arrow-up-outline"
              size="small"
              severity="secondary"
              text
              :disabled="!canManage"
              v-tooltip.top.focus="t('common.restore')"
              :aria-label="t('common.restore')"
              @click="onRestore(data as CrewResponse)"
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
              @click="onArchive(data as CrewResponse)"
            />
          </span>
        </div>
      </template>
    </Column>
    <Column header="#" header-style="width: 3rem" body-class="row-number">
      <template #body="{ index }">{{ first + index + 1 }}</template>
    </Column>
    <Column field="name" :header="t('crews.crews.columns.name')" style="min-width: 10rem" />
    <Column :header="t('crews.crews.columns.members')" style="min-width: 16rem">
      <template #body="{ data }">
        <div class="tags">
          <Tag
            v-for="member in (data as CrewResponse).members"
            :key="member.user_id"
            :value="member.full_name"
            :icon="member.is_lead ? 'mdi mdi-star' : undefined"
            :severity="member.is_lead ? 'info' : 'secondary'"
            v-tooltip.top="member.is_lead ? t('crews.crews.lead') : undefined"
          />
          <span v-if="(data as CrewResponse).members.length === 0" class="text-muted">{{
            getEmptyPlaceholder()
          }}</span>
        </div>
      </template>
    </Column>
    <Column :header="t('crews.crews.columns.methods')" style="min-width: 14rem">
      <template #body="{ data }">
        <div class="tags">
          <Tag
            v-for="label in methodLabels(data as CrewResponse)"
            :key="label"
            :value="label"
          />
          <span v-if="methodLabels(data as CrewResponse).length === 0" class="text-muted">{{
            getEmptyPlaceholder()
          }}</span>
        </div>
      </template>
    </Column>
    <Column v-if="showArchived" :header="t('common.archivedTag')" style="width: 8rem">
      <template #body="{ data }">
        <Tag
          v-if="(data as CrewResponse).archived"
          :value="t('common.archivedTag')"
          severity="warn"
          icon="mdi mdi-archive-outline"
          v-tooltip.top="t('common.archivedTagTooltip')"
        />
        <span v-else class="text-muted">{{ getEmptyPlaceholder() }}</span>
      </template>
    </Column>
    <Column :header="t('crews.crews.columns.note')" style="min-width: 10rem">
      <template #body="{ data }">
        <span v-if="(data as CrewResponse).note">{{ (data as CrewResponse).note }}</span>
        <span v-else class="text-muted">{{ getEmptyPlaceholder() }}</span>
      </template>
    </Column>
    <Column style="width: 100%" />

    <template #empty>
      <EmptyState :message="t('crews.crews.table.empty')" />
    </template>
  </DataTable>

  <ContextMenu ref="cm" :model="contextMenuItems" @hide="contextMenuItem = null" />
</template>

<style scoped lang="scss">
.tags {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-1);
}
</style>
