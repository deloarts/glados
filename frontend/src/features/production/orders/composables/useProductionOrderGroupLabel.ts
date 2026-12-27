import { useI18n } from 'vue-i18n'

import {
  formatLocalDate,
  isoWeekAndYear,
  monthName,
  startOfWeek,
  toLocalDayStart,
  weekdayName,
} from '@/core/utils/dates'
import { useMadeItemLabel } from '@/features/made-items'

import type { ProductionOrderResponse } from '../../types/productionOrdersResponse'
import type { LotResponse } from '../../types/productionLotsResponse'
import type { ProductionOrderGroupBy } from '../stores/productionOrdersFiltersStore'

/**
 * The subheader label of a row in the grouped production orders list. The
 * server sorts by the group first, so rows with the same label arrive
 * together and the label alone can tell the groups apart. The project and
 * the customer come from the order's lot, which the list loads with the
 * page.
 */
export function useProductionOrderGroupLabel() {
  const { t } = useI18n()
  const { format: madeItemLabel } = useMadeItemLabel()

  function readinessGroup(order: ProductionOrderResponse): string {
    if (order.status === 'in_progress') return t('productionOrders.groups.running')
    if (order.status !== 'queued' && order.status !== 'paused') {
      return t('productionOrders.groups.finished')
    }
    return order.ready_to_start
      ? t('productionOrders.groups.ready')
      : t('productionOrders.groups.notReady')
  }

  function plannedGroup(order: ProductionOrderResponse, cut: 'day' | 'week' | 'month'): string {
    if (!order.planned_start) return t('productionOrders.groups.unplanned')
    const day = toLocalDayStart(order.planned_start)
    if (cut === 'day') return `${weekdayName(day)} ${formatLocalDate(day)}`
    if (cut === 'month') return `${monthName(day.getMonth() + 1, 'long')} ${day.getFullYear()}`
    const monday = startOfWeek(day)
    const { week, year } = isoWeekAndYear(monday)
    return t('productionOrders.groups.week', { week, year, date: formatLocalDate(monday) })
  }

  function projectGroup(lot: LotResponse | undefined): string {
    if (!lot?.project_number) return t('productionOrders.groups.noProject')
    return lot.project_customer ? `${lot.project_number} · ${lot.project_customer}` : lot.project_number
  }

  return function groupLabel(
    order: ProductionOrderResponse,
    lot: LotResponse | undefined,
    groupBy: ProductionOrderGroupBy,
  ): string {
    switch (groupBy) {
      case 'lot':
        return order.lot_number
      case 'project':
        return projectGroup(lot)
      case 'customer':
        return lot?.project_customer || t('productionOrders.groups.noCustomer')
      case 'item':
        return madeItemLabel(order.made_item_part_number, order.made_item_revision)
      case 'machine':
        return order.machine_internal_name ?? t('productionOrders.groups.noMachine')
      case 'pool':
        return order.machine_pool_name ?? t('productionOrders.groups.noPool')
      case 'priority':
        return t(`productionQueue.priority.${order.priority}`)
      case 'status':
        return t(`productionQueue.status.${order.status}`)
      case 'ready':
        return readinessGroup(order)
      case 'day':
      case 'week':
      case 'month':
        return plannedGroup(order, groupBy)
    }
  }
}
