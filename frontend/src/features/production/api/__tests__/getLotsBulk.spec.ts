import { describe, it, expect, vi, beforeEach } from 'vitest'

import { makeLotResponse } from '@/test-utils/factories'

import type { LotResponse } from '../../types/productionLotsResponse'

const getMock = vi.fn<(path: string, options: { query: { ids: number[] } }) => Promise<LotResponse[]>>()

vi.mock('@/core/api/webRequest', () => ({
  webApi: {
    get: (path: string, options: { query: { ids: number[] } }) => getMock(path, options),
  },
}))

import { getLotsBulk } from '../getLotsBulk'

describe('getLotsBulk', () => {
  beforeEach(() => {
    getMock.mockReset()
    getMock.mockImplementation(async (_path, { query }) =>
      query.ids.map((id) => makeLotResponse({ id })),
    )
  })

  it('sends no request for no ids', async () => {
    expect(await getLotsBulk([])).toEqual([])
    expect(getMock).not.toHaveBeenCalled()
  })

  it('reads every lot in one request, each id once', async () => {
    const lots = await getLotsBulk([3, 1, 3, 2])

    expect(getMock).toHaveBeenCalledTimes(1)
    expect(getMock).toHaveBeenCalledWith('/production-lots/bulk', { query: { ids: [3, 1, 2] } })
    expect(lots.map((lot) => lot.id)).toEqual([3, 1, 2])
  })

  it('splits more than 200 ids into requests of 200 and merges the answers', async () => {
    const ids = Array.from({ length: 450 }, (_, i) => i + 1)

    const lots = await getLotsBulk(ids)

    expect(getMock.mock.calls.map(([, { query }]) => query.ids.length)).toEqual([200, 200, 50])
    expect(lots).toHaveLength(450)
  })

  it('asks every request to leave out the production orders and passes the abort signal on', async () => {
    const { signal } = new AbortController()

    await getLotsBulk(
      Array.from({ length: 201 }, (_, i) => i + 1),
      { withProductionOrders: false, signal },
    )

    expect(getMock).toHaveBeenCalledTimes(2)
    for (const [, options] of getMock.mock.calls) {
      expect(options).toEqual({
        query: { ids: expect.any(Array), with_production_orders: false },
        config: { signal },
      })
    }
  })

  it('returns only the lots the server found', async () => {
    getMock.mockResolvedValue([makeLotResponse({ id: 1 })])

    const lots = await getLotsBulk([1, 2])

    expect(lots.map((lot) => lot.id)).toEqual([1])
  })
})
