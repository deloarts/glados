import { computed, type ComputedRef } from 'vue'
import { useI18n } from 'vue-i18n'

import { formatISODate } from '@/core/utils/dates'

import type { ProductionOrderResponse } from '../types/productionOrdersResponse'

export type DeliveryLateness = Pick<
  ProductionOrderResponse,
  'delivery_late' | 'delivery_target_date' | 'delivery_days_late'
>

/**
 * The target date an order's lot will miss and by how many days. Without a
 * day count, when only the promise is red, it names the date alone. Undefined
 * for an order that is not late, so it binds straight to a tooltip.
 */
export function useDeliveryLateTooltip(
  order: () => DeliveryLateness | null | undefined,
): ComputedRef<string | undefined> {
  const { t } = useI18n()
  return computed(() => {
    const current = order()
    if (!current?.delivery_late || !current.delivery_target_date) return undefined
    const date = formatISODate(current.delivery_target_date)
    const days = current.delivery_days_late
    return days
      ? t('productionOrders.tags.deliveryLateTooltip', { date, n: days }, days)
      : t('productionOrders.tags.deliveryLateNoDays', { date })
  })
}
