<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { storeToRefs } from 'pinia'
import { FilterMatchMode } from '@openvue/core/api'

import { TABLE_ROWS_PER_PAGE_OPTIONS } from '@/core/constants/table'
import { formatDateOrDash, formatISODate, todayStart } from '@/core/utils/dates'
import { getEmptyPlaceholder } from '@/core/utils/emptyValue'
import { useLayoutStore } from '@/core/stores/layoutStore'
import { useHostStore } from '@/core/host/stores/hostStore'
import { useLocaleFormat } from '@/core/i18n/composables/useLocaleFormat'
import { useRowOpenGuard } from '@/core/composables/useRowOpenGuard'
import { useLotDetail } from '@/shared/composables/useLotDetail'
import EmptyState from '@/shared/components/EmptyState.vue'
import { MadeItemThumbnailCell, useMadeItemDetail, useMadeItemLabel } from '@/features/made-items'
import { MadeItemDetailDialog } from '@/features/made-items'
import CommittedDayMark from '../../components/CommittedDayMark.vue'
import { formatMinutesDuration, stepMethodLabel } from '../../utils/lotStepDisplay'
import { isInspectionOrder, isManualOrder } from '../../utils/queueColumnRouting'
import { productionOrderPrioritySeverity } from '../../utils/productionOrderStatus'
import { useProductionOrdersFiltersStore } from '../stores/productionOrdersFiltersStore'
import { useProductionQueueStore } from '../../stores/productionQueueStore'
import { useProductionOrdersListStore } from '../stores/productionOrdersListStore'
import { useProductionOrderGroupLabel } from '../composables/useProductionOrderGroupLabel'
import { isProductionOrderLate } from '../utils/productionOrderLateness'
import ProductionOrderActionsCell from './ProductionOrderActionsCell.vue'
import ProductionOrderColumnFilter from './ProductionOrderColumnFilter.vue'
import ProductionOrderNumberCell from './ProductionOrderNumberCell.vue'
import ProductionOrderPiecesCell from './ProductionOrderPiecesCell.vue'
import ProductionOrderSourceCell from './ProductionOrderSourceCell.vue'
import ProductionOrderStateCell from './ProductionOrderStateCell.vue'
import ProductionOrderTagsCell from './ProductionOrderTagsCell.vue'
import ProductionOrderWarningCell from './ProductionOrderWarningCell.vue'
import ProductionOrderWorkCell from './ProductionOrderWorkCell.vue'
import ExpectedSetupDialog from '../../components/ExpectedSetupDialog.vue'
import { disabledItemTooltipPt } from '@/shared/utils/menuItemTooltip'
import { useProductionOrderRowMenu } from '../composables/useProductionOrderRowMenu'
import { orderCellWarnings, type OrderWarningColumn } from '../utils/productionOrderCellWarnings'

import type {
  DataTableFilterMeta,
  DataTablePageEvent,
  DataTableRowClickEvent,
  DataTableRowContextMenuEvent,
  DataTableRowSelectEvent,
} from 'openvue/datatable'
import type { ProductionOrderResponse } from '../../types/productionOrdersResponse'
import type { LotPositionResponse, LotResponse } from '../../types/productionLotsResponse'

import type { ProductionOrderRowActions } from '../composables/useProductionOrderRowMenu'

interface OrderRow extends ProductionOrderResponse {
  _group: string
}

// Paging is server side; the view owns the page window and the actions.
const props = defineProps<{
  first: number
  rows: number
  rowActions: (order: ProductionOrderResponse) => ProductionOrderRowActions
}>()

const emit = defineEmits<{
  page: [event: DataTablePageEvent]
  open: [order: ProductionOrderResponse]
}>()

const { t } = useI18n()
const hostStore = useHostStore()
const listStore = useProductionOrdersListStore()
const filtersStore = useProductionOrdersFiltersStore()
const { isTableGridlinesEnabled, isTableStripedEnabled } = storeToRefs(useLayoutStore())
const { openLotDetail } = useLotDetail()
const madeItemDetail = useMadeItemDetail()
const { format: madeItemLabel } = useMadeItemLabel()
const { formatNumber } = useLocaleFormat()
const groupLabel = useProductionOrderGroupLabel()

// Filtering is server side; this object only exists because
// filterDisplay="row" throws without an entry per filterable column.
const FILTER_FIELDS = [
  'order',
  'state',
  'status',
  'priority',
  'project',
  'item',
  'quantity',
  'process',
  'work',
  'estimated',
  'planned_start',
  'planned_end',
  'material',
  'source',
  'note',
]
const filters: DataTableFilterMeta = Object.fromEntries(
  FILTER_FIELDS.map((field) => [field, { value: null, matchMode: FilterMatchMode.EQUALS }]),
)

// Taken once per page, so a list left open over midnight marks the late
// orders again with its next load.
const today = computed(() => {
  void listStore.items
  return todayStart()
})

// Server order is authoritative: it puts the group first and then the late
// orders or the picked sort.
const tableRows = computed<OrderRow[]>(() => {
  const groupBy = filtersStore.groupBy
  return listStore.items.map((order) => ({
    ...order,
    _group: groupBy ? groupLabel(order, lotOf(order) ?? undefined, groupBy) : '',
  }))
})

function lotOf(order: ProductionOrderResponse): LotResponse | null {
  return listStore.lotsById.get(order.lot_id) ?? null
}

function positionOf(order: ProductionOrderResponse): LotPositionResponse | null {
  return lotOf(order)?.positions?.find((p) => p.id === order.lot_position_id) ?? null
}

function processMethods(order: ProductionOrderResponse): string[] {
  const steps = positionOf(order)?.steps ?? []
  return [...new Set(steps.map((s) => stepMethodLabel(s)))]
}

function isMachineLess(order: ProductionOrderResponse): boolean {
  const steps = positionOf(order)?.steps ?? []
  return isInspectionOrder(steps) || isManualOrder(steps)
}

function massLabel(order: ProductionOrderResponse): string {
  if (order.made_item_mass === null) return getEmptyPlaceholder()
  const kg = formatNumber(order.made_item_mass / 1000, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })
  return t('productionQueue.card.massValue', { kg })
}

function warningsOf(order: ProductionOrderResponse, column: OrderWarningColumn) {
  return orderCellWarnings(order, column, isMachineLess(order))
}

// selection stays unbound for keyboard access, see the OpenVue pitfalls in
// docs/reference/frontend-conventions.md.
const { guard: guardRowOpen } = useRowOpenGuard<number>()

function onRowClick(event: DataTableRowClickEvent): void {
  const order = event.data as OrderRow
  guardRowOpen(order.id, () => emit('open', order))
}

function onRowSelect(event: DataTableRowSelectEvent): void {
  const order = event.data as OrderRow
  guardRowOpen(order.id, () => emit('open', order))
}

// The right click menu offers every action of the queue card for its row.
const contextMenu = ref()
const contextMenuOrder = ref<OrderRow | null>(null)
const { items: contextMenuItems, expectedSetupOrder } = useProductionOrderRowMenu({
  actions: () => (contextMenuOrder.value ? props.rowActions(contextMenuOrder.value) : null),
  open: {
    order: (order) => emit('open', order),
    lot: (order) => openLotDetail(order.lot_id),
    item: (order) => void madeItemDetail.openDetailById(order.made_item_id),
  },
})

function onRowContextMenu(event: DataTableRowContextMenuEvent): void {
  if (isBusy(event.data as OrderRow)) return
  contextMenu.value?.show(event.originalEvent)
}

// A row whose action waits on the server dims and takes no clicks until the
// answer arrives, and the rest of the table stays usable.
const queueStore = useProductionQueueStore()

function isBusy(order: OrderRow): boolean {
  return queueStore.busyOrderIds.has(order.id)
}

function rowClass(order: OrderRow): string | undefined {
  return isBusy(order) ? 'order-row--busy' : undefined
}

const showExpectedSetup = computed({
  get: () => expectedSetupOrder.value !== null,
  set: (visible: boolean) => {
    if (!visible) expectedSetupOrder.value = null
  },
})
</script>

<template>
  <DataTable
    :value="tableRows"
    data-key="id"
    size="small"
    :show-gridlines="isTableGridlinesEnabled"
    :striped-rows="isTableStripedEnabled"
    :row-group-mode="filtersStore.groupBy ? 'subheader' : undefined"
    :group-rows-by="filtersStore.groupBy ? '_group' : undefined"
    lazy
    paginator
    :total-records="listStore.total"
    :first="props.first"
    :rows="props.rows"
    :rows-per-page-options="TABLE_ROWS_PER_PAGE_OPTIONS"
    always-show-paginator
    filter-display="row"
    :filters="filters"
    scrollable
    scroll-height="flex"
    class="phone-columns orders-table clickable-rows"
    :row-class="rowClass"
    selection-mode="single"
    v-model:context-menu-selection="contextMenuOrder"
    @row-contextmenu="onRowContextMenu"
    @page="emit('page', $event)"
    @row-click="onRowClick"
    @row-select="onRowSelect"
  >
    <template #empty>
      <EmptyState icon="mdi mdi-factory" :message="t('productionOrders.empty.title')">
        <span class="hint">{{ t('productionOrders.empty.hint') }}</span>
      </EmptyState>
    </template>

    <template v-if="filtersStore.groupBy" #groupheader="{ data }: { data: OrderRow }">
      <span class="group-header-label" data-testid="orders-group-header">{{ data._group }}</span>
    </template>

    <Column
      :header="t('productionOrders.columns.rowNumber')"
      class="phone-row-number column-fit"
      body-class="row-number"
      :show-filter-menu="false"
    >
      <!-- Continues across pages: page 2 starts at 26, not back at 1. A
           busy row shows a spinner over its number, which keeps its place
           so the column does not change width. -->
      <template #body="{ data, index }: { data: OrderRow; index: number }">
        <span class="row-number-slot">
          <span :class="{ 'row-number-hidden': isBusy(data) }">{{ props.first + index + 1 }}</span>
          <i
            v-if="isBusy(data)"
            class="mdi mdi-loading mdi-spin row-busy-mark"
            role="status"
            :aria-label="t('productionOrders.columns.busy')"
            data-testid="order-row-busy"
          />
        </span>
      </template>
    </Column>

    <Column
      filter-field="order"
      :header="t('productionOrders.columns.order')"
      class="phone-col column-fit"
      style="min-width: 9rem"
      :show-filter-menu="false"
    >
      <template #filter>
        <ProductionOrderColumnFilter kind="order" :column="t('productionOrders.columns.order')" />
      </template>
      <template #body="{ data }: { data: OrderRow }">
        <ProductionOrderNumberCell :order="data" />
      </template>
    </Column>

    <Column
      filter-field="state"
      :header="t('productionOrders.columns.state')"
      class="column-fit"
      style="min-width: 7rem"
      :show-filter-menu="false"
    >
      <template #filter>
        <ProductionOrderColumnFilter kind="state" :column="t('productionOrders.columns.state')" />
      </template>
      <template #body="{ data }: { data: OrderRow }">
        <ProductionOrderStateCell :order="data" :warnings="warningsOf(data, 'state')" />
      </template>
    </Column>

    <Column
      filter-field="status"
      :header="t('productionOrders.columns.status')"
      class="phone-col column-fit"
      style="min-width: 10rem"
      :show-filter-menu="false"
    >
      <template #filter>
        <ProductionOrderColumnFilter kind="status" :column="t('productionOrders.columns.status')" />
      </template>
      <template #body="{ data }: { data: OrderRow }">
        <ProductionOrderTagsCell :order="data" :late="isProductionOrderLate(data, today)" />
      </template>
    </Column>

    <Column
      filter-field="priority"
      :header="t('productionOrders.columns.priority')"
      class="column-fit"
      style="min-width: 7rem"
      :show-filter-menu="false"
    >
      <template #filter>
        <ProductionOrderColumnFilter kind="priority" :column="t('productionOrders.columns.priority')" />
      </template>
      <template #body="{ data }: { data: OrderRow }">
        <!-- Tagged like the priority column of the lots list. -->
        <Tag
          :value="t(`productionQueue.priority.${data.priority}`)"
          :severity="productionOrderPrioritySeverity[data.priority]"
        />
      </template>
    </Column>

    <Column
      filter-field="project"
      :header="t('productionOrders.columns.project')"
      class="column-fit"
      style="min-width: 10rem"
      :show-filter-menu="false"
    >
      <template #filter>
        <ProductionOrderColumnFilter kind="project" :column="t('productionOrders.columns.project')" />
      </template>
      <template #body="{ data }: { data: OrderRow }">
        <div v-if="lotOf(data)?.project_number" class="stacked-cell">
          <span class="project-number">{{ lotOf(data)?.project_number }}</span>
          <span v-if="lotOf(data)?.project_customer" class="cell-sub">{{
            lotOf(data)?.project_customer
          }}</span>
        </div>
        <span v-else class="text-muted">{{ getEmptyPlaceholder() }}</span>
      </template>
    </Column>

    <!-- A narrow, unlabelled thumbnail column. -->
    <Column
      v-if="hostStore.storageEnabled"
      column-key="thumbnail"
      class="phone-thumbnail"
      style="width: 3.25rem; min-width: 3.25rem; padding: var(--space-1) var(--space-2)"
      :show-filter-menu="false"
    >
      <template #body="{ data }: { data: OrderRow }">
        <MadeItemThumbnailCell :item-id="data.made_item_id" :item-name="data.made_item_part_number" />
      </template>
    </Column>

    <Column
      filter-field="item"
      :header="t('productionOrders.columns.item')"
      class="phone-col column-fit"
      style="min-width: 12rem"
      :show-filter-menu="false"
    >
      <template #filter>
        <ProductionOrderColumnFilter kind="item" :column="t('productionOrders.columns.item')" />
      </template>
      <template #body="{ data }: { data: OrderRow }">
        <div class="stacked-cell">
          <span
            class="item-name table-link"
            role="button"
            tabindex="0"
            @click.stop="madeItemDetail.openDetailById(data.made_item_id)"
            @keydown.enter.stop="madeItemDetail.openDetailById(data.made_item_id)"
            >{{ madeItemLabel(data.made_item_part_number, data.made_item_revision) }}</span
          >
          <span v-if="lotOf(data)?.made_item_article_name" class="cell-sub">{{
            lotOf(data)?.made_item_article_name
          }}</span>
        </div>
      </template>
    </Column>

    <Column
      filter-field="quantity"
      :header="t('productionOrders.columns.quantity')"
      class="column-fit"
      style="min-width: 7rem"
      :show-filter-menu="false"
    >
      <template #filter>
        <ProductionOrderColumnFilter kind="quantity" :column="t('productionOrders.columns.quantity')" />
      </template>
      <template #body="{ data }: { data: OrderRow }">
        <ProductionOrderPiecesCell :order="data" />
      </template>
    </Column>

    <Column
      filter-field="process"
      :header="t('productionQueue.card.processMethod')"
      class="column-fit"
      style="min-width: 10rem"
      :show-filter-menu="false"
    >
      <template #filter>
        <ProductionOrderColumnFilter kind="process" :column="t('productionQueue.card.processMethod')" />
      </template>
      <template #body="{ data }: { data: OrderRow }">
        <ProductionOrderWarningCell
          :warnings="warningsOf(data, 'process')"
          :empty="processMethods(data).length === 0"
          lines
        >
          <span class="tags-row">
            <Tag
              v-for="method in processMethods(data)"
              :key="method"
              :value="method"
              severity="secondary"
            />
          </span>
        </ProductionOrderWarningCell>
      </template>
    </Column>

    <Column
      filter-field="work"
      :header="t('productionOrders.columns.work')"
      class="column-fit"
      style="min-width: 11rem"
      :show-filter-menu="false"
    >
      <template #filter>
        <ProductionOrderColumnFilter kind="work" :column="t('productionOrders.columns.work')" />
      </template>
      <template #body="{ data }: { data: OrderRow }">
        <ProductionOrderWarningCell :warnings="warningsOf(data, 'work')">
          <ProductionOrderWorkCell :order="data" :position="positionOf(data)" />
        </ProductionOrderWarningCell>
      </template>
    </Column>

    <Column
      filter-field="estimated"
      :header="t('production.lots.detail.record.execution.estimated')"
      class="column-fit"
      style="min-width: 8rem"
      :show-filter-menu="false"
    >
      <template #filter>
        <ProductionOrderColumnFilter kind="estimated" :column="t('production.lots.detail.record.execution.estimated')" />
      </template>
      <template #body="{ data }: { data: OrderRow }">
        <ProductionOrderWarningCell :warnings="warningsOf(data, 'estimated')">
          {{ formatMinutesDuration(data.estimated_duration_minutes) }}
        </ProductionOrderWarningCell>
      </template>
    </Column>

    <Column
      filter-field="planned_start"
      :header="t('productionOrders.columns.plannedStart')"
      class="column-fit"
      style="min-width: 10rem"
      :show-filter-menu="false"
    >
      <template #filter>
        <ProductionOrderColumnFilter kind="plannedStart" :column="t('productionOrders.columns.plannedStart')" />
      </template>
      <template #body="{ data }: { data: OrderRow }">
        <ProductionOrderWarningCell
          :warnings="warningsOf(data, 'plannedStart')"
          :empty="!data.planned_start"
        >
          <span class="planned-cell">
            {{ formatDateOrDash(data.planned_start) }}
            <CommittedDayMark
              v-if="data.committed && data.committed_day && data.planned_start"
              :committed-day="data.committed_day"
              :planned-start="data.planned_start"
            />
          </span>
        </ProductionOrderWarningCell>
      </template>
    </Column>

    <Column
      filter-field="planned_end"
      :header="t('productionOrders.columns.plannedEnd')"
      class="column-fit"
      style="min-width: 10rem"
      :show-filter-menu="false"
    >
      <template #filter>
        <ProductionOrderColumnFilter kind="plannedEnd" :column="t('productionOrders.columns.plannedEnd')" />
      </template>
      <template #body="{ data }: { data: OrderRow }">
        <ProductionOrderWarningCell
          :warnings="warningsOf(data, 'plannedEnd')"
          :empty="!data.planned_end"
        >
          {{ formatDateOrDash(data.planned_end) }}
        </ProductionOrderWarningCell>
        <span v-if="lotOf(data)?.required_delivery_date" class="cell-sub" data-testid="order-row-due">
          {{ t('productionOrders.columns.due', { date: formatISODate(lotOf(data)!.required_delivery_date!) }) }}
        </span>
      </template>
    </Column>

    <Column
      filter-field="material"
      :header="t('productionQueue.card.material')"
      class="column-fit"
      style="min-width: 8rem"
      :show-filter-menu="false"
    >
      <template #filter>
        <ProductionOrderColumnFilter kind="material" :column="t('productionQueue.card.material')" />
      </template>
      <template #body="{ data }: { data: OrderRow }">
        <div class="stacked-cell">
          <span>{{ data.made_item_material ?? getEmptyPlaceholder() }}</span>
          <span v-if="data.made_item_mass !== null" class="cell-sub" data-testid="order-row-mass">{{
            massLabel(data)
          }}</span>
        </div>
      </template>
    </Column>

    <Column
      filter-field="source"
      :header="t('productionQueue.card.sourceMaterial')"
      class="column-fit"
      style="min-width: 10rem"
      :show-filter-menu="false"
    >
      <template #filter>
        <ProductionOrderColumnFilter kind="source" :column="t('productionQueue.card.sourceMaterial')" />
      </template>
      <template #body="{ data }: { data: OrderRow }">
        <ProductionOrderSourceCell :order="data" :lot="lotOf(data)" />
      </template>
    </Column>

    <Column
      filter-field="note"
      :header="t('productionOrders.columns.note')"
      class="column-fit"
      style="min-width: 8rem"
      :show-filter-menu="false"
    >
      <template #filter>
        <ProductionOrderColumnFilter kind="note" :column="t('productionOrders.columns.note')" />
      </template>
      <template #body="{ data }: { data: OrderRow }">
        <span v-if="data.note" class="note-cell">{{ data.note }}</span>
        <span v-else class="text-muted">{{ getEmptyPlaceholder() }}</span>
      </template>
    </Column>

    <Column
      v-if="filtersStore.showActions"
      :header="t('productionOrders.columns.actions')"
      class="column-fit"
    >
      <template #body="{ data }: { data: OrderRow }">
        <ProductionOrderActionsCell v-bind="props.rowActions(data)" />
      </template>
    </Column>

    <!-- Takes the width the content-wide columns leave, so the table spans
         its card without stretching them. -->
    <Column />
  </DataTable>

  <ContextMenu
    ref="contextMenu"
    :model="contextMenuItems"
    :pt="disabledItemTooltipPt"
    @hide="contextMenuOrder = null"
  />
  <ExpectedSetupDialog
    v-if="expectedSetupOrder"
    v-model:visible="showExpectedSetup"
    :order="expectedSetupOrder"
  />
  <MadeItemDetailDialog
    v-model:visible="madeItemDetail.showDetail.value"
    :item="madeItemDetail.detailItem.value"
  />
</template>

<style scoped lang="scss">
:deep(.order-row--busy) {
  opacity: 0.55;
  pointer-events: none;
}

.row-number-slot {
  position: relative;
  display: inline-block;
}

.row-number-hidden {
  visibility: hidden;
}

.row-busy-mark {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--p-primary-color);
}

.orders-table {
  width: 100%;
  // Claims the card's leftover height, so scrollHeight="flex" has a definite
  // height and only the rows scroll.
  flex: 1 1 0;
  min-height: 0;
}

.group-header-label {
  font-weight: bold;
  padding-left: var(--space-4);
}

.stacked-cell {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--space-1);
}

.cell-sub {
  font-size: var(--font-size-xs);
  color: var(--p-text-muted-color);
}

.table-link {
  cursor: pointer;
  color: inherit;
  width: fit-content;

  &:hover {
    text-decoration: underline;
    color: var(--p-primary-color);
  }
}

.item-name,
.project-number {
  font-weight: 600;
}

.tags-row {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-1);
}

.planned-cell {
  display: inline-flex;
  align-items: center;
  gap: var(--space-1);
  white-space: nowrap;
}

.note-cell {
  display: inline-block;
  max-width: 18rem;
  white-space: pre-line;
}
</style>
