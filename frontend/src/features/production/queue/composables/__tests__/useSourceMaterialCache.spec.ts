import { describe, it, expect, vi, beforeEach } from 'vitest'
import { flushPromises } from '@vue/test-utils'

import type { PageResponse } from '@/core/api/types'
import type { SourceItemResponse } from '@/features/source-items'

type ListParams = { ids: number[]; limit: number }

const listMock = vi.fn<(params: ListParams) => Promise<PageResponse<SourceItemResponse>>>()

vi.mock('@/features/source-items', () => ({
  sourceItemsApi: { list: (params: ListParams) => listMock(params) },
}))

function item(id: number): SourceItemResponse {
  return { id, material: `M-${id}` } as unknown as SourceItemResponse
}

function answer(params: ListParams): Promise<PageResponse<SourceItemResponse>> {
  const items = params.ids.map(item)
  return Promise.resolve({ items, total: items.length, limit: params.limit, skip: 0 })
}

// The cache lives at module scope, so each test loads a fresh module.
async function freshCache() {
  vi.resetModules()
  const { useSourceMaterialCache } = await import('../useSourceMaterialCache')
  return useSourceMaterialCache()
}

describe('useSourceMaterialCache', () => {
  beforeEach(() => {
    listMock.mockReset()
    listMock.mockImplementation(answer)
  })

  it('asks for every item a board renders in one tick with one request', async () => {
    const { resolve } = await freshCache()

    expect(resolve(1)).toBeNull()
    expect(resolve(2)).toBeNull()
    expect(resolve(1)).toBeNull()
    expect(resolve(3)).toBeNull()
    await flushPromises()

    expect(listMock).toHaveBeenCalledTimes(1)
    expect(listMock).toHaveBeenCalledWith({ ids: [1, 2, 3], limit: 3 })
    expect(resolve(2)?.material).toBe('M-2')
  })

  it('sends no request for no item and none for an item already cached', async () => {
    const { resolve } = await freshCache()

    expect(resolve(null)).toBeNull()
    resolve(1)
    await flushPromises()
    resolve(1)
    await flushPromises()

    expect(listMock).toHaveBeenCalledTimes(1)
  })

  it('splits more than 200 items into requests of 200', async () => {
    const { resolve } = await freshCache()

    for (let id = 1; id <= 250; id++) resolve(id)
    await flushPromises()

    expect(listMock.mock.calls.map(([params]) => params.ids.length)).toEqual([200, 50])
    expect(resolve(250)?.id).toBe(250)
  })

  it('leaves the items of a failed request uncached, so the next resolve asks again', async () => {
    const { resolve } = await freshCache()
    listMock.mockRejectedValueOnce(new Error('offline'))

    resolve(1)
    await flushPromises()
    expect(resolve(1)).toBeNull()
    await flushPromises()

    expect(listMock).toHaveBeenCalledTimes(2)
    expect(resolve(1)?.id).toBe(1)
  })
})
