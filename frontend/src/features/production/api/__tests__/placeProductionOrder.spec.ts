import { describe, it, expect, vi, beforeEach } from 'vitest'

const putMock = vi.fn<(url: string, payload?: unknown) => Promise<{ data: unknown }>>()

vi.mock('@/core/api', () => ({
  default: { put: (url: string, payload?: unknown) => putMock(url, payload) },
}))

import { placeProductionOrder } from '../placeProductionOrder'

describe('placeProductionOrder', () => {
  beforeEach(() => {
    putMock.mockReset()
    putMock.mockResolvedValue({ data: { id: 1, edit_version: 4 } })
  })

  it('PUTs the drop to /production-orders/{id}/placement and returns the order', async () => {
    const payload = { machine_id: 2, machine_pool_id: null, day: '2026-08-26', expected_edit_version: 3 }

    const result = await placeProductionOrder(1, payload)

    expect(putMock).toHaveBeenCalledWith('/production-orders/1/placement', payload)
    expect(result).toEqual({ id: 1, edit_version: 4 })
  })
})
