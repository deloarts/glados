<script setup lang="ts">
import { computed } from 'vue'
import { storeToRefs } from 'pinia'
import { useI18n } from 'vue-i18n'

import NumberRangeFilter from '@/shared/components/table-filters/NumberRangeFilter.vue'
import TextFieldsFilter from '@/shared/components/forms/TextFieldsFilter.vue'
import { useProductionOrdersFiltersStore } from '../stores/productionOrdersFiltersStore'
import { useProductionOrderTableFilters } from '../composables/useProductionOrderTableFilters'

/** The columns of the production orders list that have a row filter. */
export type ProductionOrderFilterKind =
  | 'order'
  | 'state'
  | 'status'
  | 'priority'
  | 'project'
  | 'item'
  | 'quantity'
  | 'process'
  | 'work'
  | 'estimated'
  | 'plannedStart'
  | 'plannedEnd'
  | 'material'
  | 'source'
  | 'note'

// The row filter of one column of the production orders list. The kind
// picks the input, and every input reads and writes the filters store, so
// the table only places the cell.
const props = defineProps<{
  kind: ProductionOrderFilterKind
  // The column header, which names the input for screen readers.
  column: string
}>()

const { t } = useI18n()
const { statuses, priorities, readyStates, material, note } = storeToRefs(
  useProductionOrdersFiltersStore(),
)
const filters = useProductionOrderTableFilters()
// Top level refs, so the template's v-model writes them.
const {
  orderFilter,
  projectFilter,
  itemFilter,
  sourceFilter,
  workFilter,
  methodFilter,
  quantityRange,
  estimatedRange,
  plannedStartRange,
  plannedEndRange,
} = filters
const ariaLabel = computed(() => t('common.filterBy', { column: props.column }))
const anyLabel = computed(() => t('productionOrders.filters.any'))
</script>

<template>
  <TextFieldsFilter
    v-if="kind === 'order'"
    v-model="orderFilter"
    :column="column"
    :fields="filters.orderFilterFields.value"
    :placeholder="anyLabel"
  />
  <TextFieldsFilter
    v-else-if="kind === 'project'"
    v-model="projectFilter"
    :column="column"
    :fields="filters.projectFilterFields.value"
    :placeholder="anyLabel"
  />
  <TextFieldsFilter
    v-else-if="kind === 'item'"
    v-model="itemFilter"
    :column="column"
    :fields="filters.itemFilterFields.value"
    :placeholder="anyLabel"
  />
  <TextFieldsFilter
    v-else-if="kind === 'source'"
    v-model="sourceFilter"
    :column="column"
    :fields="filters.sourceFilterFields.value"
    :placeholder="anyLabel"
  />
  <MultiSelect
    v-else-if="kind === 'state'"
    :model-value="readyStates"
    :aria-label="ariaLabel"
    :options="filters.stateOptions.value"
    option-label="label"
    option-value="value"
    :placeholder="anyLabel"
    show-clear
    size="small"
    fluid
    @update:model-value="(value) => (readyStates = value ?? [])"
  />
  <MultiSelect
    v-else-if="kind === 'status'"
    :model-value="statuses"
    :aria-label="ariaLabel"
    :options="filters.statusOptions.value"
    option-label="label"
    option-value="value"
    :placeholder="t('productionOrders.filters.status')"
    show-clear
    size="small"
    fluid
    @update:model-value="(value) => (statuses = value ?? [])"
  />
  <MultiSelect
    v-else-if="kind === 'priority'"
    :model-value="priorities"
    :aria-label="ariaLabel"
    :options="filters.priorityOptions.value"
    option-label="label"
    option-value="value"
    :placeholder="anyLabel"
    show-clear
    size="small"
    fluid
    @update:model-value="(value) => (priorities = value ?? [])"
  />
  <MultiSelect
    v-else-if="kind === 'work'"
    v-model="workFilter"
    :aria-label="ariaLabel"
    :options="filters.workOptions.value"
    option-label="label"
    option-value="value"
    option-group-label="label"
    option-group-children="items"
    :placeholder="anyLabel"
    filter
    show-clear
    size="small"
    fluid
    @before-show="filters.ensureMachinesLoaded"
  />
  <MultiSelect
    v-else-if="kind === 'process'"
    v-model="methodFilter"
    :aria-label="ariaLabel"
    :options="filters.methodOptions.value"
    option-label="label"
    option-value="value"
    option-group-label="label"
    option-group-children="items"
    :placeholder="anyLabel"
    filter
    show-clear
    size="small"
    fluid
    @before-show="filters.ensureMethodsLoaded"
  />
  <NumberRangeFilter
    v-else-if="kind === 'quantity'"
    v-model="quantityRange"
    :column="column"
    :placeholder="anyLabel"
  />
  <NumberRangeFilter
    v-else-if="kind === 'estimated'"
    v-model="estimatedRange"
    :column="column"
    :unit="t('production.lots.filters.minutesShort')"
    :placeholder="anyLabel"
  />
  <DatePicker
    v-else-if="kind === 'plannedStart'"
    v-model="plannedStartRange"
    :aria-label="ariaLabel"
    selection-mode="range"
    show-button-bar
    show-clear
    :placeholder="anyLabel"
    size="small"
    fluid
  />
  <DatePicker
    v-else-if="kind === 'plannedEnd'"
    v-model="plannedEndRange"
    :aria-label="ariaLabel"
    selection-mode="range"
    show-button-bar
    show-clear
    :placeholder="anyLabel"
    size="small"
    fluid
  />
  <InputText
    v-else-if="kind === 'material'"
    v-model="material"
    :aria-label="ariaLabel"
    :placeholder="t('productionOrders.filters.searchBy')"
    size="small"
    fluid
  />
  <InputText
    v-else-if="kind === 'note'"
    v-model="note"
    :aria-label="ariaLabel"
    :placeholder="t('productionOrders.filters.searchBy')"
    size="small"
    fluid
  />
</template>
