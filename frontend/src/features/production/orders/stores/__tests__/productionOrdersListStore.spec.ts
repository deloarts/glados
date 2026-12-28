import { describe, it, expect, vi, beforeEach } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

import { makeLotResponse } from '@/test-utils/factories/lot'
import { makeProductionOrderResponse } from '@/test-utils/factories/productionOrder'

import type { PageResponse } from '@/core/api/types'
import type { ProductionOrderFilterParams } from '../../../types/productionOrdersRequest'
import type { ProductionOrderResponse } from '../../../types/productionOrdersResponse'
import type { LotResponse } from '../../../types/productionLotsResponse'

const getProductionOrdersMock =
  vi.fn<(params?: ProductionOrderFilterParams) => Promise<PageResponse<ProductionOrderResponse>>>()
const getLotsBulkMock = vi.fn<(ids: Iterable<number>) => Promise<LotResponse[]>>()

vi.mock('../../../api/getProductionOrders', () => ({
  getProductionOrders: (params?: ProductionOrderFilterParams) => getProductionOrdersMock(params),
}))
vi.mock('../../../api/getLotsBulk', () => ({
  getLotsBulk: (ids: Iterable<number>) => getLotsBulkMock(ids),
}))

import { useProductionOrdersListStore } from '../productionOrdersListStore'

function page(items: ProductionOrderResponse[], total = items.length) {
  return { items, total, limit: 25, skip: 0 }
}

describe('productionOrdersListStore', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    getProductionOrdersMock.mockReset()
    getLotsBulkMock.mockReset()
  })

  it('swaps a page in together with the lots behind its orders', async () => {
    getProductionOrdersMock.mockResolvedValue(
      page(
        [
          makeProductionOrderResponse({ id: 1, lot_id: 7 }),
          makeProductionOrderResponse({ id: 2, lot_id: 7 }),
        ],
        40,
      ),
    )
    getLotsBulkMock.mockResolvedValue([makeLotResponse({ id: 7, project_number: 'P-7' })])
    const store = useProductionOrdersListStore()

    await store.refresh({ skip: 0, limit: 25 })

    expect([...getLotsBulkMock.mock.calls[0]![0]]).toEqual([7])
    expect(store.items.map((o) => o.id)).toEqual([1, 2])
    expect(store.total).toBe(40)
    expect(store.lotsById.get(7)?.project_number).toBe('P-7')
  })

  it('loads only the lots it lacks for rows refetched on their own', async () => {
    getProductionOrdersMock.mockResolvedValueOnce(page([makeProductionOrderResponse({ id: 1, lot_id: 7 })]))
    getLotsBulkMock.mockResolvedValueOnce([makeLotResponse({ id: 7 })])
    const store = useProductionOrdersListStore()
    await store.refresh({})

    getProductionOrdersMock.mockResolvedValueOnce(
      page([
        makeProductionOrderResponse({ id: 1, lot_id: 7 }),
        makeProductionOrderResponse({ id: 3, lot_id: 9 }),
      ]),
    )
    getLotsBulkMock.mockResolvedValueOnce([makeLotResponse({ id: 9 })])
    const rows = await store.fetchRows({ ids: [1, 3] })

    expect(rows.map((o) => o.id)).toEqual([1, 3])
    expect([...getLotsBulkMock.mock.calls[1]![0]]).toEqual([9])
    expect([...store.lotsById.keys()].sort()).toEqual([7, 9])
  })

  it('swaps a returned order into its row and leaves orders off the page out', async () => {
    getProductionOrdersMock.mockResolvedValueOnce(
      page([
        makeProductionOrderResponse({ id: 1, pinned: true }),
        makeProductionOrderResponse({ id: 2 }),
      ]),
    )
    getLotsBulkMock.mockResolvedValueOnce([])
    const store = useProductionOrdersListStore()
    await store.refresh({})

    store.patchRows([
      makeProductionOrderResponse({ id: 1, pinned: false }),
      makeProductionOrderResponse({ id: 5 }),
    ])

    expect(store.items.map((o) => [o.id, o.pinned])).toEqual([
      [1, false],
      [2, false],
    ])
  })

  it('reloads only the lots it is given', async () => {
    getLotsBulkMock.mockResolvedValueOnce([makeLotResponse({ id: 9, project_number: 'P-9' })])
    const store = useProductionOrdersListStore()

    await store.refreshLots([9])

    expect([...getLotsBulkMock.mock.calls[0]![0]]).toEqual([9])
    expect(store.lotsById.get(9)?.project_number).toBe('P-9')
  })

  it('reloads quietly without the loading state', async () => {
    getProductionOrdersMock.mockResolvedValue(page([makeProductionOrderResponse({ id: 5 })], 9))
    getLotsBulkMock.mockResolvedValue([])
    const store = useProductionOrdersListStore()

    const reload = store.refreshQuietly({ skip: 0, limit: 25 })
    expect(store.loading).toBe(false)
    await reload

    expect(store.items.map((o) => o.id)).toEqual([5])
    expect(store.total).toBe(9)
  })

  it('drops a quiet reload the user overtook with a page of their own', async () => {
    let answerQuiet: (value: PageResponse<ProductionOrderResponse>) => void = () => {}
    getProductionOrdersMock
      .mockReturnValueOnce(new Promise((resolve) => (answerQuiet = resolve)))
      .mockResolvedValueOnce(page([makeProductionOrderResponse({ id: 2 })]))
    getLotsBulkMock.mockResolvedValue([])
    const store = useProductionOrdersListStore()

    const quiet = store.refreshQuietly({ skip: 0, limit: 25 })
    await store.refresh({ skip: 25, limit: 25 })
    answerQuiet(page([makeProductionOrderResponse({ id: 1 })]))
    await quiet

    expect(store.items.map((o) => o.id)).toEqual([2])
  })
})
