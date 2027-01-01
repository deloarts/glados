import { describe, expect, it } from 'vitest'

import { saveRowsInOrder, withoutSavedDemands } from '../saveRows'

describe('saveRowsInOrder', () => {
  it('stops at the first failure and tells the saved rows from the failed one', async () => {
    const asked: string[] = []
    const broken = new Error('refused')

    const outcome = await saveRowsInOrder(['a', 'b', 'c'], async (row) => {
      asked.push(row)
      if (row === 'b') throw broken
      return row.toUpperCase()
    })

    expect(asked).toEqual(['a', 'b'])
    expect(outcome).toEqual({
      saved: ['a'],
      results: ['A'],
      failure: { row: 'b', error: broken },
    })
  })

  it('goes on with the rows it started with when the panel rebuilds them', async () => {
    const rows = [1, 2, 3]

    const outcome = await saveRowsInOrder(rows, async (row) => {
      rows.length = 0
      return row
    })

    expect(outcome.saved).toEqual([1, 2, 3])
    expect(outcome.failure).toBeNull()
  })
})

describe('withoutSavedDemands', () => {
  it('keeps the demands no saved row covers', () => {
    const selected = [{ id: 1 }, { id: 2 }, { id: 3 }]

    expect(withoutSavedDemands(selected, [{ demands: [{ id: 1 }, { id: 3 }] }])).toEqual([{ id: 2 }])
  })
})
