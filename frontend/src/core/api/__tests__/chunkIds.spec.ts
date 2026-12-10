import { describe, it, expect } from 'vitest'

import { chunkIds, MAX_IDS_PER_REQUEST } from '../chunkIds'

describe('chunkIds', () => {
  it('returns no chunk for no ids', () => {
    expect(chunkIds([])).toEqual([])
  })

  it('drops repeats and keeps the first order', () => {
    expect(chunkIds([5, 2, 5, 9, 2])).toEqual([[5, 2, 9]])
  })

  it('splits at the request limit', () => {
    const ids = Array.from({ length: MAX_IDS_PER_REQUEST + 1 }, (_, i) => i)

    const chunks = chunkIds(ids)

    expect(chunks.map((chunk) => chunk.length)).toEqual([MAX_IDS_PER_REQUEST, 1])
  })

  it('takes a smaller size and any iterable', () => {
    expect(chunkIds(new Set([1, 2, 3]), 2)).toEqual([[1, 2], [3]])
  })
})
