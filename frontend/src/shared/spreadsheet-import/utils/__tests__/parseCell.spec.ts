import { describe, expect, it } from 'vitest'

import { localIsoDate, parseDate, parseNumber } from '../parseCell'

const NBSP = '\u00a0'
const NARROW_NBSP = '\u202f'

describe('parseNumber', () => {
  it.each<[unknown, number | null]>([
    [12, 12],
    [0.5, 0.5],
    [null, null],
    ['  ', null],
    [' - ', null],
    ['–', null],
    ['12', 12],
    ['+12', 12],
    ['-12,5', -12.5],
    ['12,5', 12.5],
    ['12.5', 12.5],
    ['0.125', 0.125],
    ['.5', 0.5],
    ['1.2345', 1.2345],
    // The German decimal comma, also before three digits.
    ['1,234', 1.234],
    ['1.234,56', 1234.56],
    ['1,234.56', 1234.56],
    ['12.345.678', 12345678],
    ['12,345,678', 12345678],
    ['1.234.567,8', 1234567.8],
    ['1 234,5', 1234.5],
    [`1${NBSP}234`, 1234],
    [`1${NARROW_NBSP}234`, 1234],
    ["1'234.50", 1234.5],
  ])('reads %j as %j', (text, value) => {
    expect(parseNumber(text)).toEqual({ value, issue: null })
  })

  it.each([
    ['1.234', 1.234, 1234],
    ['12.500', 12.5, 12500],
    ['-1.234', -1.234, -1234],
  ])('marks %s, which is %d or %d', (text, value, alternative) => {
    expect(parseNumber(text)).toEqual({ value, issue: 'ambiguous', alternative })
  })

  it.each(['12 Stk', '€ 5', '1e3', '12-5', '1.23.456', '1,23,456', '12.34,5', '--5', '.', NaN, Infinity])(
    'refuses %s',
    (text) => {
      expect(parseNumber(text)).toEqual({ value: null, issue: 'invalid' })
    },
  )
})

describe('parseDate', () => {
  it.each<[unknown, string | null]>([
    [null, null],
    ['', null],
    ['-', null],
    [new Date(2026, 3, 3), '2026-04-03'],
    [new Date(2026, 3, 3, 23, 59), '2026-04-03'],
    ['2026-04-03', '2026-04-03'],
    ['2026-4-3', '2026-04-03'],
    ['2026/04/03', '2026-04-03'],
    ['20260403', '2026-04-03'],
    // The written day, whatever time and offset follow.
    ['2026-04-03T22:00:00.000Z', '2026-04-03'],
    ['2026-04-03 08:30', '2026-04-03'],
    ['3.4.2026', '2026-04-03'],
    ['03.04.2026', '2026-04-03'],
    ['3. 4. 2026', '2026-04-03'],
    ['03.04.2026 08:30', '2026-04-03'],
    ['23/04/2026', '2026-04-23'],
    ['23-04-2026', '2026-04-23'],
    ['04/04/2026', '2026-04-04'],
  ])('reads %s as %s', (text, value) => {
    expect(parseDate(text)).toEqual({ value, issue: null })
  })

  it('marks a day and month that can be swapped, day first', () => {
    expect(parseDate('03/04/2026')).toEqual({
      value: '2026-04-03',
      issue: 'ambiguous',
      alternative: '2026-03-04',
    })
  })

  it.each([
    ['04/23/2026', '2026-04-23'],
    ['3.4.26', '2026-04-03'],
    [46115, '2026-04-03'],
  ])('marks %s, read as %s without another reading', (text, value) => {
    expect(parseDate(text)).toEqual({ value, issue: 'ambiguous' })
  })

  it.each(['31.02.2026', '3.4.', '3. April 2026', 'KW 14', '1.1.1999', '13/13/2026', 12.5, 5, 9999999999])(
    'refuses %s',
    (text) => {
      expect(parseDate(text)).toEqual({ value: null, issue: 'invalid' })
    },
  )

  it('keeps the calendar day of a Date in the local time zone', () => {
    expect(localIsoDate(new Date(2026, 0, 1))).toBe('2026-01-01')
  })
})
