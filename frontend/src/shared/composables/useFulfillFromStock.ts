import { computed, ref } from 'vue'
import type { Ref } from 'vue'

import { extractApiError } from '@/core/utils/errors'

export interface UseFulfillFromStockOptions {
  /** Getter for the id of the demand the dialog shows. */
  demandId: () => number | undefined
  /** Getter for how much of the demand nothing covers yet, once it is known. */
  unallocated: () => number | undefined
  fulfill: (
    demandId: number,
    quantity: number,
  ) => Promise<{ quantity_fulfilled: number; demand_status_changed_to?: string | null }>
  /** The dialog's one inline error, shared with its other actions. */
  errorMessage: Ref<string | null>
  successMessage: (quantity: number) => string
  /** Shown when the request fails with something `extractApiError` can't read. */
  unknownErrorMessage: () => string
  /** Called after every fulfilment, before `onStatusChanged`. */
  onFulfilled?: () => void
  /** Called when the fulfilment changed the demand's status. */
  onStatusChanged: () => void
}

/**
 * The "Fulfill from stock" row of a demand detail dialog, the same for
 * bought, made and source items: a quantity up to what is still
 * unallocated, the request, and its success message or error.
 */
export function useFulfillFromStock(options: UseFulfillFromStockOptions) {
  const fulfillQuantity = ref<number | null>(null)
  const fulfillingFromStock = ref(false)
  const fulfillFromStockMessage = ref<string | null>(null)

  const canFulfillFromStock = computed(() => {
    const quantity = fulfillQuantity.value
    const unallocated = options.unallocated()
    return !!quantity && quantity > 0 && (unallocated === undefined || quantity <= unallocated)
  })

  function resetFulfillFromStock(): void {
    fulfillQuantity.value = null
    fulfillFromStockMessage.value = null
  }

  async function onFulfillFromStock(): Promise<void> {
    const demandId = options.demandId()
    if (demandId === undefined || !fulfillQuantity.value) return

    fulfillingFromStock.value = true
    fulfillFromStockMessage.value = null
    options.errorMessage.value = null

    try {
      const result = await options.fulfill(demandId, fulfillQuantity.value)
      fulfillFromStockMessage.value = options.successMessage(result.quantity_fulfilled)
      fulfillQuantity.value = null
      options.onFulfilled?.()
      if (result.demand_status_changed_to) options.onStatusChanged()
    } catch (e) {
      options.errorMessage.value = extractApiError(e) ?? options.unknownErrorMessage()
    } finally {
      fulfillingFromStock.value = false
    }
  }

  return {
    fulfillQuantity,
    fulfillingFromStock,
    fulfillFromStockMessage,
    canFulfillFromStock,
    resetFulfillFromStock,
    onFulfillFromStock,
  }
}
