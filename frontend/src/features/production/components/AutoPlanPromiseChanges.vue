<script setup lang="ts">
// The promises an Auto-Plan draft would change, in one table: the lots
// grouped by their project, the project's own promise spanning its lots, and
// for each the status and forecast finish now against the ones the draft
// gives. A project whose promise changes while none of its lots does gets a
// row of its own. A status that changes is marked as turning; a later or
// earlier finish alone is not.
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { storeToRefs } from 'pinia'

import { useLayoutStore } from '@/core/stores/layoutStore'
import { formatISODate } from '@/core/utils/dates'
import { getEmptyPlaceholder } from '@/core/utils/emptyValue'
import { useMergedCellAlignment } from '@/shared/composables/useMergedCellAlignment'
import { useRowGroupHover } from '@/shared/composables/useRowGroupHover'
import { promiseStatusIcon, promiseStatusSeverity } from '@/shared/promise'

import type { PromiseStatus } from '@/shared/promise'
import type { PromiseChangeResponse } from '../types/scheduleBoardResponse'

const props = defineProps<{
  lots: PromiseChangeResponse[]
  projects: PromiseChangeResponse[]
}>()

const { t } = useI18n()
const { isTableGridlinesEnabled, isTableStripedEnabled } = storeToRefs(useLayoutStore())

interface PromiseRow {
  key: string
  project_number: string
  project: PromiseChangeResponse | null
  lot: PromiseChangeResponse | null
}

const rows = computed<PromiseRow[]>(() => {
  const projectByNumber = new Map(props.projects.map((project) => [project.number, project]))
  const lotRows = props.lots.map((lot) => {
    const number = lot.project_number ?? getEmptyPlaceholder()
    return { key: `lot-${lot.id}`, project_number: number, project: projectByNumber.get(number) ?? null, lot }
  })
  const withLots = new Set(lotRows.map((row) => row.project_number))
  const projectRows = props.projects
    .filter((project) => !withLots.has(project.number))
    .map((project) => ({ key: `project-${project.id}`, project_number: project.number, project, lot: null }))
  // Rowspan groups only rows that follow each other.
  return [...lotRows, ...projectRows].sort(
    (a, b) =>
      a.project_number.localeCompare(b.project_number) ||
      (a.lot?.number ?? '').localeCompare(b.lot?.number ?? ''),
  )
})

// As in the lots table, the project cells sit beside the project's first lot,
// and a project's rows are striped and hovered as one block.
const sectionEl = ref<HTMLElement | null>(null)
useMergedCellAlignment(sectionEl, [rows])
const { hoveredGroup, groupParity, rowHoverListeners } = useRowGroupHover(rows, (row) => row.project_number)

function rowClass(row: PromiseRow): string[] {
  return [
    ...(isTableStripedEnabled.value && groupParity.value.get(row.project_number) === 1 ? ['project-row--striped'] : []),
    ...(hoveredGroup.value === row.project_number ? ['project-row--hovered'] : []),
  ]
}

function day(value: string | null | undefined): string {
  return value ? formatISODate(value) : getEmptyPlaceholder()
}

function statusLabel(status: string): string {
  return t(`production.promise.status.${status}`)
}
</script>

<template>
  <section ref="sectionEl" class="autoplan-promises" v-on="rowHoverListeners" data-testid="autoplan-promise-changes">
    <p v-if="rows.length === 0" class="empty-note">
      {{ t('productionSchedule.autoPlan.review.promises.none') }}
    </p>
    <DataTable
      v-else
      :value="rows"
      data-key="key"
      size="small"
      row-group-mode="rowspan"
      group-rows-by="project_number"
      :show-gridlines="isTableGridlinesEnabled"
      :row-class="rowClass"
      scrollable
      scroll-height="flex"
      data-testid="autoplan-promise-lots"
    >
      <!-- Both project columns take field="project_number", so OpenVue spans
           them across the project's lots. -->
      <Column field="project_number" class="column-fit" :header="t('productionSchedule.autoPlan.review.promises.project')">
        <template #body="{ data }: { data: PromiseRow }">
          <span class="promise-number">{{ data.project_number }}</span>
          <Tag
            v-if="data.project?.turns"
            severity="warn"
            :value="t('productionSchedule.autoPlan.review.promises.turns')"
          />
        </template>
      </Column>
      <Column
        field="project_number"
        class="column-fit"
        :header="t('productionSchedule.autoPlan.review.promises.projectPromise')"
      >
        <template #body="{ data }: { data: PromiseRow }">
          <div v-if="data.project" class="promise-cell" data-testid="autoplan-promise-project">
            <Tag
              v-if="data.project.before_status"
              :value="statusLabel(data.project.before_status)"
              :severity="promiseStatusSeverity[data.project.before_status as PromiseStatus]"
              :icon="promiseStatusIcon[data.project.before_status as PromiseStatus]"
            />
            <span>{{ day(data.project.before_finish) }}</span>
            <span aria-hidden="true">→</span>
            <Tag
              :value="statusLabel(data.project.after_status)"
              :severity="promiseStatusSeverity[data.project.after_status as PromiseStatus]"
              :icon="promiseStatusIcon[data.project.after_status as PromiseStatus]"
            />
            <span>{{ day(data.project.after_finish) }}</span>
          </div>
          <span v-else class="text-muted">{{ getEmptyPlaceholder() }}</span>
        </template>
      </Column>
      <Column class="column-fit" :header="t('productionSchedule.autoPlan.review.promises.lot')">
        <template #body="{ data }: { data: PromiseRow }">
          <template v-if="data.lot">
            <span class="promise-number">{{ data.lot.number }}</span>
            <Tag
              v-if="data.lot.turns"
              severity="warn"
              :value="t('productionSchedule.autoPlan.review.promises.turns')"
            />
          </template>
          <span v-else class="text-muted">{{ getEmptyPlaceholder() }}</span>
        </template>
      </Column>
      <Column class="column-fit" :header="t('productionSchedule.autoPlan.review.promises.target')">
        <template #body="{ data }: { data: PromiseRow }">{{ day(data.lot?.target_date) }}</template>
      </Column>
      <Column class="column-fit" :header="t('productionSchedule.autoPlan.review.promises.before')">
        <template #body="{ data }: { data: PromiseRow }">
          <div v-if="data.lot" class="promise-cell">
            <Tag
              v-if="data.lot.before_status"
              :value="statusLabel(data.lot.before_status)"
              :severity="promiseStatusSeverity[data.lot.before_status as PromiseStatus]"
              :icon="promiseStatusIcon[data.lot.before_status as PromiseStatus]"
            />
            <span>{{ day(data.lot.before_finish) }}</span>
          </div>
        </template>
      </Column>
      <Column class="column-fit" :header="t('productionSchedule.autoPlan.review.promises.after')">
        <template #body="{ data }: { data: PromiseRow }">
          <div v-if="data.lot" class="promise-cell">
            <Tag
              :value="statusLabel(data.lot.after_status)"
              :severity="promiseStatusSeverity[data.lot.after_status as PromiseStatus]"
              :icon="promiseStatusIcon[data.lot.after_status as PromiseStatus]"
            />
            <span>{{ day(data.lot.after_finish) }}</span>
          </div>
        </template>
      </Column>
      <Column />
    </DataTable>
  </section>
</template>

<style scoped lang="scss">
.autoplan-promises {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-height: 0;
}

/* stylelint-disable selector-disallowed-list -- the project rows are styled by the classes rowClass sets on OpenVue's rows and cells, and must outrank the theme's own row rules */
// Merged cells anchor to the top so useMergedCellAlignment's padding places
// them against the project's first lot.
:deep(.p-datatable-tbody > tr > td[rowspan]) {
  vertical-align: top;
}

:deep(.p-datatable-tbody > tr.project-row--striped) {
  background: var(--p-datatable-row-striped-background);
}

// main.scss uses !important for the hovered row, so this has to as well.
:deep(.p-datatable-tbody > tr.project-row--hovered > td) {
  background: color-mix(in srgb, var(--p-primary-color) 10%, transparent) !important;
}
/* stylelint-enable selector-disallowed-list */

.promise-number {
  font-weight: 500;
  margin-right: var(--space-2);
}

.promise-cell {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  font-size: var(--font-size-sm);
  white-space: nowrap;
}
</style>
