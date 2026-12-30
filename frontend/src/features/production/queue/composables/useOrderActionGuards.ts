import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import { Permission } from '@/core/auth/permissions'
import { usePermissions } from '@/core/composables/usePermissions'
import { useMissingPermission } from '@/shared/composables/useMissingPermission'

import type { ProductionOrderResponse } from '../../types/productionOrdersResponse'
import type { LotResponse } from '../../types/productionLotsResponse'

/**
 * What blocks the actions of a production order, and the tooltip that names
 * it, shared by the queue card and the production orders list. `canWrite`
 * and `canManage` stand for write:production_orders and
 * manage:production_orders. The lot is null until it has loaded, which
 * leaves the position's steps unknown.
 */
export function useOrderActionGuards(options: {
  order: () => ProductionOrderResponse
  lot: () => LotResponse | null
  canWrite: () => boolean
  canManage: () => boolean
  outOfSequence?: () => boolean
}) {
  const { t } = useI18n()
  const { hasPermission } = usePermissions()
  const { missing } = useMissingPermission()

  const steps = computed(() => {
    const order = options.order()
    return options.lot()?.positions?.find((p) => p.id === order.lot_position_id)?.steps ?? []
  })

  // A pure manual position never gets a machine. False until the lot loads.
  const isManualPosition = computed(
    () => steps.value.length > 0 && steps.value.every((s) => !s.fabrication_method_requires_machine),
  )

  // Operating an inspection position also needs write:inspections, as the
  // backend enforces.
  const canOperateInspection = computed(
    () =>
      !steps.value.some((s) => s.role === 'inspection') ||
      hasPermission(Permission.WRITE_INSPECTIONS),
  )

  // A pool order can start, since the start dialog picks the machine. Only an
  // order with neither blocks, unless its position is manual.
  const needsMachineOrPool = computed(() => {
    const order = options.order()
    return !isManualPosition.value && order.machine_id === null && order.machine_pool_id == null
  })

  // The backend's verdict on whether Start would be accepted right now.
  const startBlocked = computed(
    () => needsMachineOrPool.value || !canOperateInspection.value || !options.order().can_start,
  )

  // Without the rights the actions stay visible but disabled, naming the
  // missing permission.
  const writeBlocked = computed(() =>
    options.canWrite() ? '' : missing(Permission.WRITE_PRODUCTION_ORDERS),
  )
  const manageBlocked = computed(() =>
    options.canManage() ? '' : missing(Permission.MANAGE_PRODUCTION_ORDERS),
  )

  const completeBlocked = computed<string | undefined>(() => {
    if (writeBlocked.value) return writeBlocked.value
    if (!canOperateInspection.value) return t('productionQueue.card.inspectionPermissionTooltip')
    return undefined
  })

  // What happens to a piece at an inspection is a QA decision, so scrapping
  // it there needs the same permission as its result.
  const scrapBlocked = computed(() =>
    canOperateInspection.value ? '' : t('production.errors.inspectionPermission'),
  )

  // The most actionable message first. Out of sequence is a hint, not a block.
  const startBlockedTooltip = computed<string | undefined>(() => {
    if (writeBlocked.value) return writeBlocked.value
    if (needsMachineOrPool.value) return t('productionQueue.card.noMachineTooltip')
    if (!canOperateInspection.value) return t('productionQueue.card.inspectionPermissionTooltip')
    if (!options.order().can_start) return t('productionQueue.card.cannotStartTooltip')
    if (options.outOfSequence?.()) return t('productionQueue.card.outOfSequenceTooltip')
    return undefined
  })

  return {
    isManualPosition,
    canOperateInspection,
    startBlocked,
    writeBlocked,
    manageBlocked,
    completeBlocked,
    scrapBlocked,
    startBlockedTooltip,
  }
}
