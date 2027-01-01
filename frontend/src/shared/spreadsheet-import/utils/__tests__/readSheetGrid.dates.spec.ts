import { describe, expect, it } from 'vitest'
import * as XLSX from 'xlsx'

import { parseDate } from '../parseCell'
import { readSheetGrid } from '../readSheetGrid'

describe('readSheetGrid, date cells', () => {
  // A draft is kept as JSON, which wrote a Date in UTC: 3 April at midnight in
  // Vienna came back as 2 April.
  it('gives the calendar day as text, which a stored draft keeps', async () => {
    const sheet = XLSX.utils.aoa_to_sheet([['Date'], [new Date(2026, 3, 3)], ['1.234']], {
      cellDates: true,
    })
    const book = XLSX.utils.book_new()
    XLSX.utils.book_append_sheet(book, sheet, 'S')
    const bytes = XLSX.write(book, { type: 'array', bookType: 'xlsx' }) as ArrayBuffer
    const file = { arrayBuffer: async () => bytes } as File

    const grid = await readSheetGrid(file)

    expect(grid).toEqual([['Date'], ['2026-04-03'], ['1.234']])
    const restored = JSON.parse(JSON.stringify(grid)) as unknown[][]
    expect(parseDate(restored[1]![0])).toEqual({ value: '2026-04-03', issue: null })
  })
})
