import { ref } from 'vue'

import { createFiltersStore } from '@/shared/stores/createFiltersStore'
import type { FiltersStoreBase } from '@/shared/stores/createFiltersStore'

import type {
  ProductionOrderPriority,
  ProductionOrderSortBy,
  ProductionOrderStatus,
} from '../../types/productionOrdersRequest'

/**
 * How the production orders list groups its rows. Day, week and month all
 * group by the planned start, which the server sorts by, and differ only in
 * how the list cuts the dates into groups.
 */
/** The states of the list's state column, as the ready_states filter names them. */
export type ProductionOrderReadyState = 'running' | 'ready' | 'not_ready'

/** The on and off filters the views bar offers as buttons. */
export type ProductionOrderQuickFilter =
  | 'showCompleted'
  | 'showCanceled'
  | 'lateDelivery'
  | 'lateCommitted'
  | 'hideNotReady'
  | 'inspectionsOnly'

export type ProductionOrderGroupBy =
  | 'lot'
  | 'project'
  | 'customer'
  | 'item'
  | 'machine'
  | 'pool'
  | 'priority'
  | 'status'
  | 'ready'
  | 'day'
  | 'week'
  | 'month'

// A type alias, since createFiltersStore needs an implicit index signature
// that an interface does not get.
type ProductionOrdersFilterFields = {
  search: string
  // The list shows the open orders by default, as the board does. The two
  // toggles add the finished ones, and a status picked in the column filter
  // replaces all three.
  showCompleted: boolean
  showCanceled: boolean
  lateDelivery: boolean
  lateCommitted: boolean
  hideNotReady: boolean
  inspectionsOnly: boolean
  statuses: ProductionOrderStatus[]
  priorities: ProductionOrderPriority[]
  machineIds: number[]
  machinePoolIds: number[]
  orderNumber: string
  lotNumber: string
  projectNumber: string
  customer: string
  itemPartNumber: string
  itemArticleName: string
  readyStates: ProductionOrderReadyState[]
  quantityMin: number | null
  quantityMax: number | null
  fabricationMethodIds: number[]
  inspectionMethodIds: number[]
  estimatedMinutesMin: number | null
  estimatedMinutesMax: number | null
  plannedStartFrom: Date | null
  plannedStartTo: Date | null
  plannedEndFrom: Date | null
  plannedEndTo: Date | null
  material: string
  sourceDimension: string
  sourceType: string
  note: string
}

function extend(base: FiltersStoreBase<ProductionOrdersFilterFields, ProductionOrderSortBy, true>) {
  const groupBy = ref<ProductionOrderGroupBy | null>(null)
  // The actions column is hidden until the views bar shows it, as on every
  // list.
  const showActions = ref(false)

  // Picking the active grouping again clears it, as on the lots list.
  function setGroupBy(value: ProductionOrderGroupBy): void {
    groupBy.value = groupBy.value === value ? null : value
  }

  function clearGroupBy(): void {
    groupBy.value = null
  }

  function toggleShowActions(): void {
    showActions.value = !showActions.value
  }

  function toggle(field: ProductionOrderQuickFilter): void {
    base[field].value = !base[field].value
  }

  return {
    state: { groupBy, showActions, setGroupBy, clearGroupBy, toggleShowActions, toggle },
    onClear: () => {
      groupBy.value = null
    },
  }
}

export const useProductionOrdersFiltersStore = createFiltersStore<
  ProductionOrdersFilterFields,
  ProductionOrderSortBy,
  true,
  ReturnType<typeof extend>['state']
>('productionOrdersFilters', {
  // A factory, so every clearAll() hands out fresh arrays rather than the
  // same default array a MultiSelect may have been bound to.
  defaults: () => ({
    search: '',
    showCompleted: false,
    showCanceled: false,
    lateDelivery: false,
    lateCommitted: false,
    hideNotReady: false,
    inspectionsOnly: false,
    statuses: [],
    priorities: [],
    machineIds: [],
    machinePoolIds: [],
    orderNumber: '',
    lotNumber: '',
    projectNumber: '',
    customer: '',
    itemPartNumber: '',
    itemArticleName: '',
    readyStates: [],
    quantityMin: null,
    quantityMax: null,
    fabricationMethodIds: [],
    inspectionMethodIds: [],
    estimatedMinutesMin: null,
    estimatedMinutesMax: null,
    plannedStartFrom: null,
    plannedStartTo: null,
    plannedEndFrom: null,
    plannedEndTo: null,
    material: '',
    sourceDimension: '',
    sourceType: '',
    note: '',
  }),
  // Arrays need a length check, since the default equality compares by
  // reference.
  isActive: (fields) =>
    Object.values(fields).some((value) =>
      Array.isArray(value) ? value.length > 0 : value !== '' && value !== null && value !== false,
    ),
  sortable: true,
  extend,
})
