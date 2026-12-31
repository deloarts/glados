import { describe, expect, it } from 'vitest'

import { decimalSign, readPastedNumber } from '../numberEntry'

describe('numberEntry', () => {
  it('knows the decimal sign of both languages', () => {
    expect(decimalSign('de-AT')).toBe(',')
    expect(decimalSign('en-GB')).toBe('.')
  })

  it.each([
    ['2.5', '.', '2.5'],
    ['2,5', '.', '2.5'],
    ['1,500', '.', '1500'],
    ['0,125', '.', '0.125'],
    ['0.125', ',', '0,125'],
    ['-0,125', '.', '-0.125'],
    ['1,234,567.5', '.', '1234567.5'],
    ['1.500', ',', '1500'],
    ['€ 1.234,50', ',', '€ 1234,50'],
    ['2.5', ',', '2,5'],
    ['1.234,5', '.', null],
    ['1,234.5', ',', null],
  ] as const)('reads %s with the sign %s as %s', (text, sign, expected) => {
    expect(readPastedNumber(text, sign)).toBe(expected)
  })
})
