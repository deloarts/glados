import { computed, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import { extractApiError } from '@/core/utils/errors'
import { useAppToast } from '@/core/composables/useAppToast'
import { reassignProductionOrderMachine } from '../../api/reassignProductionOrderMachine'
import { useProductionLotsStore } from '../../stores/productionLotsStore'
import { productionErrorKey } from '../../utils/productionErrors'
import { ordersToRoute } from '../../utils/productionOrderConflicts'
import { assignInternalPosition } from '../api/assignInternalPosition'
import { useProductionLotsSelectionStore } from '../stores/productionLotsSelectionStore'

import type { SelectedItem } from '../stores/productionLotsSelectionStore'
import type { AssignInternalPositionOrderInput } from '../../types/productionLotsRequest'

export function rowKey(item: SelectedItem): string {
  return `${item.lotId}:${item.position.id}`
}

interface Rows {
  /** Whether the row creates a new order rather than routing existing ones. */
  isFresh: (item: SelectedItem) => boolean
  /** Why the row cannot be sent, or null when it can. */
  blockedReason: (item: SelectedItem) => string | null
  /** The new order of a fresh row. */
  orderInput: (item: SelectedItem) => AssignInternalPositionOrderInput
  /** Saves the times typed for a fresh row, and calls `onSaved` per step. */
  saveTimes: (item: SelectedItem, onSaved: () => void) => Promise<void>
  /** Called when a submit left nothing in the selection. */
  onDone: () => void
}

// Sends the selected steps of the lots list to the chosen target, one row at
// a time. A row leaves the selection once all of it got there, every other
// row stays with the reason in it.
export function useManageProductionSubmit(rows: Rows) {
  const { t } = useI18n()
  const toast = useAppToast()
  const lotsStore = useProductionLotsStore()
  const selectionStore = useProductionLotsSelectionStore()

  const submitting = ref(false)
  const errorMessage = ref<string | null>(null)
  // Why the last submit could not assign a row, by row key.
  const rowErrors = reactive<Record<string, string>>({})

  const canSubmit = computed(() =>
    selectionStore.items.some((item) => rows.blockedReason(item) === null),
  )

  function clearErrors(): void {
    errorMessage.value = null
    for (const key of Object.keys(rowErrors)) delete rowErrors[key]
  }

  function errorText(e: unknown): string {
    const key = productionErrorKey(e)
    if (key) return t(key)
    return extractApiError(e) ?? t('production.lots.detail.manageProduction.errors.unknown')
  }

  // Routes every order of the row. The ones that got there leave the row, so
  // a second try sends only the rest. Answers whether any went, and the first
  // refusal.
  async function routeOrders(item: SelectedItem): Promise<{ sent: boolean; error: unknown }> {
    const machine = selectionStore.selectedMachine
    const target = machine
      ? { machine_id: machine.id }
      : { machine_pool_id: selectionStore.selectedPool!.id }
    const routed: number[] = []
    let error: unknown = null
    for (const order of ordersToRoute(item.position)) {
      try {
        await reassignProductionOrderMachine(order.id, target)
        routed.push(order.id)
      } catch (e) {
        error ??= e
      }
    }
    if (error !== null) selectionStore.removeOrders(item.lotId, item.position.id, routed)
    return { sent: routed.length > 0, error }
  }

  // The times go first, so the new order starts with the right duration, and
  // a row whose times were refused is not assigned.
  async function assignFresh(item: SelectedItem): Promise<{ sent: boolean; error: unknown }> {
    let sent = false
    try {
      await rows.saveTimes(item, () => {
        sent = true
      })
      await assignInternalPosition(item.lotId, item.position.id, {
        orders: [rows.orderInput(item)],
      })
      return { sent: true, error: null }
    } catch (error) {
      return { sent, error }
    }
  }

  async function submit(): Promise<void> {
    if (!canSubmit.value) return

    submitting.value = true
    clearErrors()
    const failedLabels: string[] = []
    const changedLots = new Set<number>()
    let assigned = 0

    // The store replaces its array on every change, so this loop keeps the one it began with.
    for (const item of selectionStore.items) {
      // Stays in the list with its reason until a target covers it.
      if (rows.blockedReason(item) !== null) continue

      const { sent, error } = rows.isFresh(item) ? await assignFresh(item) : await routeOrders(item)
      // A row that failed half way changed its lot as well.
      if (sent) changedLots.add(item.lotId)
      if (error === null) {
        selectionStore.removeItem(item.lotId, item.position.id)
        assigned += 1
      } else {
        failedLabels.push(`${item.lotNumber} #${item.position.sequence}`)
        rowErrors[rowKey(item)] = errorText(error)
      }
    }

    submitting.value = false
    if (changedLots.size > 0) {
      changedLots.forEach((lotId) => selectionStore.forgetLot(lotId))
      lotsStore.triggerRefresh()
    }
    if (assigned > 0) {
      toast.success(
        t('production.lots.detail.manageProduction.title'),
        t('production.lots.listManage.assigned', assigned),
      )
    }
    if (failedLabels.length > 0) {
      errorMessage.value = t('production.lots.listManage.batchError', {
        items: failedLabels.join(', '),
      })
    }
    if (selectionStore.items.length === 0) rows.onDone()
  }

  return { submitting, errorMessage, rowErrors, canSubmit, clearErrors, submit }
}
