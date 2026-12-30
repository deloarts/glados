import { computed, ref, type ComputedRef, type Ref } from 'vue'
import { useI18n } from 'vue-i18n'

import { Permission } from '@/core/auth/permissions'
import { hasAction } from '@/core/utils/lifecycleActions'
import { useMissingPermission } from '@/shared/composables/useMissingPermission'
import { useDocumentRowLinks } from '@/shared/documents'
import { useOrderActionGuards, useOrderCardMoreMenu, useProductionOrderPrint } from '../../queue'

import type { MenuItem } from 'openvue/menuitem'
import type { ProductionOrderResponse } from '../../types/productionOrdersResponse'
import type { LotResponse } from '../../types/productionLotsResponse'

type OrderHandler = ((order: ProductionOrderResponse) => unknown) | undefined

/** What one row of the list can do, as the view binds it to the row. */
export interface ProductionOrderRowActions {
  order: ProductionOrderResponse
  lot: LotResponse | null
  canWrite: boolean
  canManage: boolean
  onStart?: OrderHandler
  onPause?: OrderHandler
  onSplit?: OrderHandler
  onMerge?: OrderHandler
  onComplete?: OrderHandler
  onCancel?: OrderHandler
  onScrap?: OrderHandler
  onTogglePin?: OrderHandler
  onUncommit?: OrderHandler
}

/**
 * The right click menu of the production orders list in the shape every
 * context menu keeps: Open and Open in New Tab, then the order's lot and
 * item, then every action of the queue card with the card's guards. A step
 * the row cannot take stays in the menu, disabled, and every disabled entry
 * names what blocks it, the order's status or a missing right, in its title,
 * which `disabledItemTooltipPt` shows.
 * The expected setup dialog outlives the menu, so the order it edits is
 * kept apart from the menu's row.
 */
export function useProductionOrderRowMenu(options: {
  actions: () => ProductionOrderRowActions | null
  open: {
    order: (order: ProductionOrderResponse) => void
    lot: (order: ProductionOrderResponse) => void
    item: (order: ProductionOrderResponse) => void
  }
}): { items: ComputedRef<MenuItem[]>; expectedSetupOrder: Ref<ProductionOrderResponse | null> } {
  const { t } = useI18n()
  const { missing } = useMissingPermission()
  const { canPrint, print } = useProductionOrderPrint()
  const links = useDocumentRowLinks()

  // Only read while a row is set, since every computed below is lazy and
  // the items bail out first without one.
  const current = (): ProductionOrderRowActions => options.actions() as ProductionOrderRowActions

  const guards = useOrderActionGuards({
    order: () => current().order,
    lot: () => current().lot,
    canWrite: () => current().canWrite,
    canManage: () => current().canManage,
  })

  const expectedSetupOrder = ref<ProductionOrderResponse | null>(null)

  const moreItems = useOrderCardMoreMenu({
    order: () => current().order,
    writeBlocked: guards.writeBlocked,
    manageBlocked: guards.manageBlocked,
    scrapBlocked: guards.scrapBlocked,
    run: {
      split: () => current().onSplit?.(current().order),
      merge: () => current().onMerge?.(current().order),
      uncommit: () => current().onUncommit?.(current().order),
      scrap: () => current().onScrap?.(current().order),
      cancel: () => current().onCancel?.(current().order),
    },
    openExpectedSetup: () => (expectedSetupOrder.value = current().order),
  })

  function blockedItem(item: MenuItem, blocked: string | undefined): MenuItem {
    return blocked ? { ...item, disabled: true, title: blocked } : item
  }

  const items = computed<MenuItem[]>(() => {
    const row = options.actions()
    if (!row) return []
    const order = row.order
    const terminal = order.status === 'completed' || order.status === 'canceled'
    const result: MenuItem[] = [
      {
        label: t('productionOrders.contextMenu.openOrder'),
        icon: 'mdi mdi-open-in-app',
        command: () => options.open.order(order),
      },
      {
        label: t('productionOrders.contextMenu.openInNewTab'),
        icon: 'mdi mdi-open-in-new',
        command: () =>
          links.openInNewTab({ name: 'ProductionOrderDetail', params: { id: order.id } }),
      },
      { separator: true },
      {
        label: t('productionOrders.contextMenu.openLot'),
        icon: 'mdi mdi-package-variant-closed',
        command: () => options.open.lot(order),
      },
      {
        label: t('productionOrders.contextMenu.openItem'),
        icon: 'mdi mdi-cube-outline',
        command: () => options.open.item(order),
      },
    ]

    // The card's action bar. A step the order's status rules out stays,
    // disabled, so the menu keeps its shape from row to row.
    const waiting = order.status === 'queued' || order.status === 'paused'
    const statusBlocks = (needsRunning: string): string =>
      terminal ? t('productionOrders.contextMenu.blocked.finished') : needsRunning
    const canPause = !terminal && hasAction(order, 'pause')
    const canComplete = !terminal && hasAction(order, 'record_completion')
    result.push(
      { separator: true },
      blockedItem(
        {
          label:
            order.status === 'paused'
              ? t('productionQueue.card.actions.resume')
              : t('productionQueue.card.actions.start'),
          icon: order.status === 'paused' ? 'mdi mdi-play-circle-outline' : 'mdi mdi-play',
          command: () => row.onStart?.(order),
        },
        !waiting
          ? statusBlocks(t('productionOrders.contextMenu.blocked.alreadyRunning'))
          : guards.startBlocked.value || !row.canWrite
            ? (guards.startBlockedTooltip.value ?? guards.writeBlocked.value)
            : undefined,
      ),
      blockedItem(
        {
          label: t('productionQueue.card.actions.pause'),
          icon: 'mdi mdi-pause',
          command: () => row.onPause?.(order),
        },
        canPause
          ? guards.writeBlocked.value || undefined
          : statusBlocks(t('productionOrders.contextMenu.blocked.pauseNotRunning')),
      ),
      blockedItem(
        {
          label: t('productionQueue.card.actions.complete'),
          icon: 'mdi mdi-check',
          command: () => row.onComplete?.(order),
        },
        canComplete
          ? guards.completeBlocked.value
          : statusBlocks(t('productionOrders.contextMenu.blocked.completeNotRunning')),
      ),
    )

    // The card's header buttons, which stay on a finished order.
    const printBlocked = canPrint.value ? undefined : missing(Permission.PRINT_DOCUMENTS)
    result.push(
      { separator: true },
      blockedItem(
        {
          label: order.pinned ? t('productionQueue.card.unpin') : t('productionQueue.card.pin'),
          icon: order.pinned ? 'mdi mdi-pin-off-outline' : 'mdi mdi-pin-outline',
          command: () => row.onTogglePin?.(order),
        },
        guards.manageBlocked.value || undefined,
      ),
      blockedItem(
        {
          label: t('productionQueue.card.printLabel'),
          icon: 'mdi mdi-tag-outline',
          command: () => void print(order, 'production_order_label'),
        },
        printBlocked,
      ),
      blockedItem(
        {
          label: t('productionQueue.card.printDocket'),
          icon: 'mdi mdi-file-document-outline',
          command: () => void print(order, 'production_order_docket'),
        },
        printBlocked,
      ),
    )

    // The card's More menu sits behind a button that needs the write right,
    // so here every entry it does not block itself takes that block.
    if (!terminal && moreItems.value.length > 0) {
      const writeBlocked = guards.writeBlocked.value
      result.push(
        { separator: true },
        ...moreItems.value.map((item) =>
          item.separator || item.disabled ? item : blockedItem(item, writeBlocked || undefined),
        ),
      )
    }
    return result
  })

  return { items, expectedSetupOrder }
}
