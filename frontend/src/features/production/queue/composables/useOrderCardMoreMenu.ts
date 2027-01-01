import { computed, type ComputedRef } from 'vue'
import { useI18n } from 'vue-i18n'
import type { MenuItem } from 'openvue/menuitem'

import { Permission } from '@/core/auth/permissions'
import { hasAction } from '@/core/utils/lifecycleActions'
import { useMissingPermission } from '@/shared/composables/useMissingPermission'
import { useProductionOrderCancel } from './useProductionOrderCancel'

import type { ProductionOrderResponse } from '../../types/productionOrdersResponse'

export type OrderCardMenuAction = 'split' | 'merge' | 'uncommit' | 'scrap' | 'cancel'

/**
 * The items of the queue card's "more" menu. A menu item carries no tooltip,
 * so a disabled item names what blocks it in its title. The expected setup
 * needs the right to update the order, on a pinned order the right to
 * manage it; uncommitting changes the floor's week, so it needs the planning
 * permission.
 */
export function useOrderCardMoreMenu(options: {
  order: () => ProductionOrderResponse
  writeBlocked: ComputedRef<string>
  manageBlocked: ComputedRef<string>
  scrapBlocked: ComputedRef<string>
  run: Record<OrderCardMenuAction, () => void>
  openExpectedSetup: () => void
}): ComputedRef<MenuItem[]> {
  const { t } = useI18n()
  const { missing } = useMissingPermission()
  const { cancelBlocked } = useProductionOrderCancel()

  return computed<MenuItem[]>(() => {
    const order = options.order()
    const items: MenuItem[] = []
    if (order.status === 'queued') {
      const blocked = order.pinned ? options.manageBlocked.value : options.writeBlocked.value
      items.push({
        label: t('productionQueue.card.actions.expectedSetup'),
        icon: 'mdi mdi-timer-cog-outline',
        disabled: blocked !== '',
        title: blocked || undefined,
        command: options.openExpectedSetup,
      })
    }
    if (hasAction(order, 'split') && order.quantity > 1) {
      items.push({
        label: t('productionQueue.card.actions.split'),
        icon: 'mdi mdi-call-split',
        command: options.run.split,
      })
    }
    if (hasAction(order, 'merge')) {
      items.push({
        label: t('productionQueue.card.actions.merge'),
        icon: 'mdi mdi-call-merge',
        command: options.run.merge,
      })
    }
    if (items.length > 0) items.push({ separator: true })
    if (order.committed) {
      const blocked = missing(Permission.WRITE_PRODUCTION_PLAN)
      items.push({
        label: t('productionQueue.card.actions.uncommit'),
        icon: 'mdi mdi-calendar-remove',
        disabled: blocked !== '',
        title: blocked || undefined,
        command: options.run.uncommit,
      })
    }
    if (hasAction(order, 'scrap')) {
      items.push({
        label: t('productionQueue.card.actions.scrap'),
        icon: 'mdi mdi-delete-alert-outline',
        disabled: options.scrapBlocked.value !== '',
        title: options.scrapBlocked.value || undefined,
        command: options.run.scrap,
      })
    }
    if (hasAction(order, 'cancel')) {
      const blocked = cancelBlocked(order)
      items.push({
        label: t('productionQueue.card.actions.cancel'),
        icon: 'mdi mdi-close',
        disabled: blocked !== '',
        title: blocked || undefined,
        command: options.run.cancel,
      })
    }
    return items
  })
}
