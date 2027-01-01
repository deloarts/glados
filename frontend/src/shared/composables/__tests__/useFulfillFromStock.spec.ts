import { describe, expect, it, vi } from 'vitest'
import { ref } from 'vue'

import { useFulfillFromStock } from '../useFulfillFromStock'
import type { UseFulfillFromStockOptions } from '../useFulfillFromStock'

type Fulfill = UseFulfillFromStockOptions['fulfill']

function setup(fulfill = vi.fn<Fulfill>(), unallocated: number | undefined = 5) {
  const errorMessage = ref<string | null>('an older error')
  const onFulfilled = vi.fn<() => void>()
  const onStatusChanged = vi.fn<() => void>()
  const row = useFulfillFromStock({
    demandId: () => 7,
    unallocated: () => unallocated,
    fulfill,
    errorMessage,
    successMessage: (quantity) => `took ${quantity}`,
    unknownErrorMessage: () => 'unknown',
    onFulfilled,
    onStatusChanged,
  })
  return { row, errorMessage, onFulfilled, onStatusChanged, fulfill }
}

describe('useFulfillFromStock', () => {
  it('offers a quantity up to what is still unallocated', () => {
    const { row } = setup()
    expect(row.canFulfillFromStock.value).toBe(false)
    row.fulfillQuantity.value = 5
    expect(row.canFulfillFromStock.value).toBe(true)
    row.fulfillQuantity.value = 6
    expect(row.canFulfillFromStock.value).toBe(false)
  })

  it('shows what it took and empties the field', async () => {
    const fulfill = vi.fn<Fulfill>().mockResolvedValue({ quantity_fulfilled: 3 })
    const { row, errorMessage, onFulfilled, onStatusChanged } = setup(fulfill)
    row.fulfillQuantity.value = 3

    await row.onFulfillFromStock()

    expect(fulfill).toHaveBeenCalledWith(7, 3)
    expect(row.fulfillFromStockMessage.value).toBe('took 3')
    expect(row.fulfillQuantity.value).toBeNull()
    expect(errorMessage.value).toBeNull()
    expect(onFulfilled).toHaveBeenCalledOnce()
    expect(onStatusChanged).not.toHaveBeenCalled()
  })

  it('reports a changed status', async () => {
    const fulfill = vi
      .fn<Fulfill>()
      .mockResolvedValue({ quantity_fulfilled: 5, demand_status_changed_to: 'fulfilled' })
    const { row, onStatusChanged } = setup(fulfill)
    row.fulfillQuantity.value = 5

    await row.onFulfillFromStock()

    expect(onStatusChanged).toHaveBeenCalledOnce()
  })

  it('keeps the quantity and shows the error when the request fails', async () => {
    const { row, errorMessage } = setup(vi.fn().mockRejectedValue(new Error()))
    row.fulfillQuantity.value = 2

    await row.onFulfillFromStock()

    expect(errorMessage.value).toBe('unknown')
    expect(row.fulfillQuantity.value).toBe(2)
    expect(row.fulfillingFromStock.value).toBe(false)
  })
})
