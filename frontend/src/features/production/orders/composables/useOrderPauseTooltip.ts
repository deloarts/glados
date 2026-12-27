import { computed, type ComputedRef } from 'vue'
import { useI18n } from 'vue-i18n'

import { formatISODateTime } from '@/core/utils/dates'
import { pauseCauseLabelKey } from '../../utils/pauseCauses'
import { currentPause } from '../utils/productionOrderPause'

import type { ProductionOrderResponse } from '../../types/productionOrdersResponse'

/**
 * Since when and why an order is paused: the cause picked when pausing, or
 * the lot's hold. Undefined for an order that is not paused, so it binds
 * straight to a tooltip.
 */
export function useOrderPauseTooltip(
  order: () => ProductionOrderResponse,
): ComputedRef<string | undefined> {
  const { t } = useI18n()
  return computed(() => {
    const pause = currentPause(order())
    if (!pause) return undefined
    const why =
      pause.reason === 'lot_hold'
        ? t('productionOrders.tags.pausedLotHold')
        : pause.pause_cause
          ? t(pauseCauseLabelKey(pause.pause_cause))
          : t('productionOrders.tags.pausedNoCause')
    return `${t('productionOrders.tags.pausedSince', { date: formatISODateTime(pause.paused_at) })}\n${why}`
  })
}
