<script setup lang="ts">
import { computed } from 'vue'
import { storeToRefs } from 'pinia'
import { useI18n } from 'vue-i18n'

import ViewsBar from '@/shared/components/resource-view/ViewsBar.vue'
import { HelpButton } from '@/shared/help'
import { useProductionOrdersFiltersStore } from '../stores/productionOrdersFiltersStore'
import { useProductionOrdersListStore } from '../stores/productionOrdersListStore'
import { useProductionOrdersMode } from '../composables/useProductionOrdersMode'

import type { MenuItem } from 'openvue/menuitem'
import type {
  ProductionOrderGroupBy,
  ProductionOrderQuickFilter,
} from '../stores/productionOrdersFiltersStore'

// The production orders list's views bar. `compact` puts the quick filters
// behind one split button, for a bar that would not fit on one row (see
// ProductionOrdersViews).
defineProps<{
  compact?: boolean
}>()

const { t } = useI18n()
const filtersStore = useProductionOrdersFiltersStore()
const listStore = useProductionOrdersListStore()
const { setMode } = useProductionOrdersMode()
const { search, sortBy, groupBy, showActions } = storeToRefs(filtersStore)

const QUICK_FILTERS: { field: ProductionOrderQuickFilter; icon: string; testId: string }[] = [
  { field: 'showCompleted', icon: 'mdi mdi-check-circle-outline', testId: 'orders-views-show-completed' },
  { field: 'showCanceled', icon: 'mdi mdi-close-circle-outline', testId: 'orders-views-show-canceled' },
  { field: 'lateDelivery', icon: 'mdi mdi-clock-alert-outline', testId: 'orders-views-late-delivery' },
  { field: 'lateCommitted', icon: 'mdi mdi-calendar-alert', testId: 'orders-views-late-committed' },
  { field: 'hideNotReady', icon: 'mdi mdi-timer-sand', testId: 'orders-views-hide-not-ready' },
  { field: 'inspectionsOnly', icon: 'mdi mdi-clipboard-check-outline', testId: 'orders-views-inspections-only' },
]

const GROUPS: { value: ProductionOrderGroupBy; icon: string }[] = [
  { value: 'lot', icon: 'mdi mdi-ticket-confirmation-outline' },
  { value: 'project', icon: 'mdi mdi-folder-outline' },
  { value: 'customer', icon: 'mdi mdi-account-tie-outline' },
  { value: 'item', icon: 'mdi mdi-cog-outline' },
  { value: 'machine', icon: 'mdi mdi-robot-industrial-outline' },
  { value: 'pool', icon: 'mdi mdi-view-grid-outline' },
  { value: 'priority', icon: 'mdi mdi-priority-high' },
  { value: 'status', icon: 'mdi mdi-flag-outline' },
  { value: 'ready', icon: 'mdi mdi-timer-sand' },
  { value: 'day', icon: 'mdi mdi-calendar-today' },
  { value: 'week', icon: 'mdi mdi-calendar-week' },
  { value: 'month', icon: 'mdi mdi-calendar-month' },
]

const groupByItems = computed<MenuItem[]>(() =>
  GROUPS.map((group) => ({
    label: t(`productionOrders.views.groupByItems.${group.value}`),
    icon: group.icon,
    command: () => filtersStore.setGroupBy(group.value),
  })),
)

// Names the active grouping on the button, since there are many to pick.
const groupByLabel = computed(() =>
  groupBy.value
    ? t('productionOrders.views.groupByActive', {
        group: t(`productionOrders.views.groupByItems.${groupBy.value}`),
      })
    : undefined,
)

// Without a sort picked the list shows the late orders first, so that entry
// clears the sort.
const sortByItems = computed<MenuItem[]>(() => [
  {
    label: t('productionOrders.views.sortByItems.lateFirst'),
    icon: 'mdi mdi-clock-alert-outline',
    command: () => filtersStore.clearSort(),
  },
  {
    label: t('productionOrders.views.sortByItems.plannedAsc'),
    icon: 'mdi mdi-sort-clock-ascending',
    command: () => filtersStore.setSort('planned_start', 'asc'),
  },
  {
    label: t('productionOrders.views.sortByItems.plannedDesc'),
    icon: 'mdi mdi-sort-clock-descending',
    command: () => filtersStore.setSort('planned_start', 'desc'),
  },
  {
    label: t('productionOrders.views.sortByItems.priority'),
    icon: 'mdi mdi-priority-high',
    command: () => filtersStore.setSort('priority', 'asc'),
  },
  {
    label: t('productionOrders.views.sortByItems.lotNumberAsc'),
    icon: 'mdi mdi-sort-alphabetical-ascending',
    command: () => filtersStore.setSort('lot_number', 'asc'),
  },
  {
    label: t('productionOrders.views.sortByItems.orderNumberAsc'),
    icon: 'mdi mdi-sort-alphabetical-ascending',
    command: () => filtersStore.setSort('production_order_number', 'asc'),
  },
  {
    label: t('productionOrders.views.sortByItems.queueSequence'),
    icon: 'mdi mdi-sort-numeric-ascending',
    command: () => filtersStore.setSort('queue_sequence', 'asc'),
  },
  {
    label: t('productionOrders.views.sortByItems.createdDesc'),
    icon: 'mdi mdi-sort-clock-descending',
    command: () => filtersStore.setSort('created', 'desc'),
  },
])

function checkIcon(on: boolean): string {
  return on ? 'mdi mdi-checkbox-marked-outline' : 'mdi mdi-checkbox-blank-outline'
}

const quickFilterCount = computed(
  () => QUICK_FILTERS.filter((filter) => filtersStore[filter.field]).length,
)

const quickFiltersLabel = computed(() =>
  quickFilterCount.value > 0
    ? t('productionOrders.views.quickFiltersCount', { n: quickFilterCount.value })
    : t('productionOrders.views.quickFilters'),
)

const quickFilterItems = computed<MenuItem[]>(() =>
  QUICK_FILTERS.map((filter) => ({
    label: t(`productionOrders.views.${filter.field}`),
    icon: checkIcon(filtersStore[filter.field]),
    command: () => filtersStore.toggle(filter.field),
  })),
)

// The split button itself clears the quick filters, as Group By and Sort By
// clear theirs.
function clearQuickFilters(): void {
  for (const filter of QUICK_FILTERS) {
    if (filtersStore[filter.field]) filtersStore.toggle(filter.field)
  }
}
</script>

<template>
  <ViewsBar
    id-prefix="production-orders"
    :show-actions="showActions"
    :group-by-items="groupByItems"
    :group-by-active="!!groupBy"
    :group-by-label="groupByLabel"
    :sort-by-items="sortByItems"
    :sort-by-active="!!sortBy"
    :has-active-filters="filtersStore.hasActiveFilters"
    v-model:search="search"
    :search-placeholder="t('productionOrders.views.searchPlaceholder')"
    @sync="listStore.triggerRefresh()"
    @toggle-show-actions="filtersStore.toggleShowActions()"
    @clear-group-by="filtersStore.clearGroupBy()"
    @clear-sort-by="filtersStore.clearSort()"
    @clear="filtersStore.clearAll()"
  >
    <template #start-extra>
      <Button
        :label="t('productionOrders.views.board')"
        icon="mdi mdi-view-column"
        severity="contrast"
        text
        data-testid="orders-views-board"
        @click="setMode('board')"
      />
    </template>
    <template #extra>
      <Divider layout="vertical" />
      <SplitButton
        v-if="compact"
        :label="quickFiltersLabel"
        icon="mdi mdi-filter-variant"
        severity="contrast"
        :text="quickFilterCount === 0"
        :model="quickFilterItems"
        data-testid="orders-views-quick-filters"
        @click="clearQuickFilters"
      />
      <template v-else>
        <Button
          v-for="filter in QUICK_FILTERS"
          :key="filter.field"
          :label="t(`productionOrders.views.${filter.field}`)"
          :icon="filter.icon"
          severity="contrast"
          :text="!filtersStore[filter.field]"
          v-tooltip.bottom="t(`productionOrders.views.${filter.field}Tooltip`)"
          :data-testid="filter.testId"
          @click="filtersStore.toggle(filter.field)"
        />
      </template>
    </template>
    <!-- The list has no actions of its own and so no controls bar, which
         leaves the views bar to close with the handbook button. The tab is
         also the one /production opens on, whose path names no page, so the
         slug is spelled out. -->
    <template #end>
      <HelpButton rounded slug="production/orders" />
    </template>
  </ViewsBar>
</template>
