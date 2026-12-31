import { dateToParam } from '@/core/utils/dates'

import type { FilterSortDir } from '@/shared/stores/createFiltersStore'
import type {
  ProductionOrderFilterParams,
  ProductionOrderPriority,
  ProductionOrderSortBy,
  ProductionOrderStatus,
} from '../../types/productionOrdersRequest'
import type {
  ProductionOrderGroupBy,
  ProductionOrderReadyState,
} from '../stores/productionOrdersFiltersStore'

/** The open statuses the list shows by default, as the queue board does. */
export const OPEN_ORDER_STATUSES: ProductionOrderStatus[] = ['queued', 'in_progress', 'paused']

/** The filter values the request is built from; the filters store satisfies it. */
export interface ProductionOrderListFilterState {
  search: string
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
  groupBy: ProductionOrderGroupBy | null
}

const SERVER_GROUP: Record<ProductionOrderGroupBy, NonNullable<ProductionOrderFilterParams['group_by']>> = {
  lot: 'lot',
  project: 'project',
  customer: 'customer',
  item: 'item',
  machine: 'machine',
  pool: 'pool',
  priority: 'priority',
  status: 'status',
  ready: 'ready',
  day: 'planned',
  week: 'planned',
  month: 'planned',
}

// A status picked in the column filter wins over the toggles, which only
// add the finished statuses to the open ones.
function statusParam(filters: ProductionOrderListFilterState): ProductionOrderStatus[] {
  if (filters.statuses.length > 0) return filters.statuses
  return [
    ...OPEN_ORDER_STATUSES,
    ...(filters.showCompleted ? (['completed'] as const) : []),
    ...(filters.showCanceled ? (['canceled'] as const) : []),
  ]
}

// Both toggles on show the orders late in either way.
function lateKindsParam(
  filters: ProductionOrderListFilterState,
): ProductionOrderFilterParams['late_kinds'] {
  const kinds = [
    ...(filters.lateDelivery ? (['delivery'] as const) : []),
    ...(filters.lateCommitted ? (['committed_day'] as const) : []),
  ]
  return kinds.length > 0 ? kinds : undefined
}

/**
 * The filter half of a GET /production-orders request: everything but the
 * page and the sort, so the live refetch of single rows applies the same
 * filters. Empty fields are left out.
 */
export function buildProductionOrderFilterParams(
  filters: ProductionOrderListFilterState,
): ProductionOrderFilterParams {
  const params: ProductionOrderFilterParams = {
    statuses: statusParam(filters),
    search: filters.search || undefined,
    priorities: filters.priorities.length > 0 ? filters.priorities : undefined,
    machine_ids: filters.machineIds.length > 0 ? filters.machineIds : undefined,
    machine_pool_ids: filters.machinePoolIds.length > 0 ? filters.machinePoolIds : undefined,
    order_number: filters.orderNumber || undefined,
    lot_number: filters.lotNumber || undefined,
    project_number: filters.projectNumber || undefined,
    customer: filters.customer || undefined,
    item_part_number: filters.itemPartNumber || undefined,
    item_article_name: filters.itemArticleName || undefined,
    ready_states: filters.readyStates.length > 0 ? filters.readyStates : undefined,
    quantity_min: filters.quantityMin ?? undefined,
    quantity_max: filters.quantityMax ?? undefined,
    step_fabrication_method_ids:
      filters.fabricationMethodIds.length > 0 ? filters.fabricationMethodIds : undefined,
    step_inspection_method_ids:
      filters.inspectionMethodIds.length > 0 ? filters.inspectionMethodIds : undefined,
    estimated_minutes_min: filters.estimatedMinutesMin ?? undefined,
    estimated_minutes_max: filters.estimatedMinutesMax ?? undefined,
    planned_start_from: dateToParam(filters.plannedStartFrom) ?? undefined,
    planned_start_to: dateToParam(filters.plannedStartTo) ?? undefined,
    planned_end_from: dateToParam(filters.plannedEndFrom) ?? undefined,
    planned_end_to: dateToParam(filters.plannedEndTo) ?? undefined,
    material: filters.material || undefined,
    source_dimension: filters.sourceDimension || undefined,
    source_type: filters.sourceType || undefined,
    note: filters.note || undefined,
    late_kinds: lateKindsParam(filters),
    hide_not_ready: filters.hideNotReady || undefined,
    step_role: filters.inspectionsOnly ? 'inspection' : undefined,
  }
  for (const key of Object.keys(params) as (keyof ProductionOrderFilterParams)[]) {
    if (params[key] === undefined) delete params[key]
  }
  return params
}

/**
 * The whole request of one page. Without a sort picked the list shows the
 * late orders first and the rest by planned start. A grouping sorts by its
 * group first on the server, so a group stays together across pages.
 */
export function buildProductionOrderListParams(
  filters: ProductionOrderListFilterState & {
    sortBy: ProductionOrderSortBy | null
    sortDir: FilterSortDir
  },
  page: { skip: number; limit: number },
): ProductionOrderFilterParams {
  return {
    ...buildProductionOrderFilterParams(filters),
    ...(filters.groupBy ? { group_by: SERVER_GROUP[filters.groupBy] } : {}),
    ...(filters.sortBy
      ? { order_by: filters.sortBy, order_dir: filters.sortDir }
      : { order_by: 'late' as const }),
    skip: page.skip,
    limit: page.limit,
  }
}
