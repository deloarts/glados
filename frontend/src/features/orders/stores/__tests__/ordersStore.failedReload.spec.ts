import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

import { makeOrderResponse } from '@/test-utils/factories'

const deliverMock = vi.fn<(...args: unknown[]) => Promise<unknown>>()
const updateMock = vi.fn<(...args: unknown[]) => Promise<unknown>>()
const getOrderMock = vi.fn<(id: number) => Promise<unknown>>()

vi.mock('../../api/deliverOrderItem', () => ({
  deliverOrderItem: (...args: unknown[]) => deliverMock(...args),
}))
vi.mock('../../api/updateOrder', () => ({
  updateOrder: (...args: unknown[]) => updateMock(...args),
}))
vi.mock('../../api/getOrder', () => ({ getOrder: (id: number) => getOrderMock(id) }))

import { useOrdersStore } from '../ordersStore'

// A booking that is stored must not look failed, or it is booked again.
describe('ordersStore after a failed reload', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    deliverMock.mockReset().mockResolvedValue({})
    updateMock.mockReset()
    getOrderMock.mockReset().mockRejectedValue(new Error('no network'))
  })

  it('reports the delivery as booked and asks the table to load', async () => {
    const store = useOrdersStore()
    store.items = [makeOrderResponse({ id: 3 })]

    await expect(store.deliverItem(3, 9, 5)).resolves.toBeUndefined()

    expect(deliverMock).toHaveBeenCalledOnce()
    expect(store.refreshTrigger).toBe(1)
  })

  it('still reports a delivery the server refused', async () => {
    deliverMock.mockRejectedValue(new Error('refused'))
    const store = useOrdersStore()

    await expect(store.deliverItem(3, 9, 5)).rejects.toThrow('refused')
    expect(getOrderMock).not.toHaveBeenCalled()
  })

  it('returns the saved order of an edit', async () => {
    const saved = makeOrderResponse({ id: 3, edit_version: 7 })
    updateMock.mockResolvedValue(saved)
    const store = useOrdersStore()

    await expect(store.update(3, {} as never)).resolves.toEqual(saved)
  })
})
