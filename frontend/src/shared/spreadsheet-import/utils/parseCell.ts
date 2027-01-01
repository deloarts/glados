// Reads the numbers and dates of a spreadsheet by fixed rules. A German and an
// English sheet write the same value differently, and a wrong guess becomes a
// wrong quantity or delivery date without anyone noticing. So a text with two
// readings is marked, with the other reading at hand, and a text that is no
// number or date is refused rather than turned into something.

export interface ParsedCell<T> {
  value: T | null
  /** `ambiguous`: a value was chosen, `invalid`: there is none. */
  issue: 'ambiguous' | 'invalid' | null
  /** The other reading of an ambiguous text. */
  alternative?: T
}

const EMPTY = { value: null, issue: null } as const
const INVALID = { value: null, issue: 'invalid' } as const

/** Also a cell that holds only a dash, the usual way to write "none". */
function isEmpty(value: unknown): boolean {
  return value === null || value === undefined || /^\s*[-–—]*\s*$/.test(String(value))
}

// ── Numbers ─────────────────────────────────────────────────────────────

const GROUP_BLANKS = /[\s'’]/g
const GROUPED_BY = { '.': /^\d{1,3}(\.\d{3})+$/, ',': /^\d{1,3}(,\d{3})+$/ }

function decimal(whole: string, fraction: string): number {
  return Number(`${whole || '0'}.${fraction || '0'}`)
}

/** An unsigned number of digits, dots and commas, or null when it is none. */
function readDigits(text: string): ParsedCell<number> {
  if (!/^[\d.,]*\d[\d.,]*$/.test(text)) return INVALID
  const lastDot = text.lastIndexOf('.')
  const lastComma = text.lastIndexOf(',')
  if (lastDot < 0 && lastComma < 0) return { value: Number(text), issue: null }

  if (lastDot >= 0 && lastComma >= 0) {
    // The later one is the decimal mark, the other one groups the thousands.
    const at = Math.max(lastDot, lastComma)
    const whole = text.slice(0, at)
    const fraction = text.slice(at + 1)
    const group = lastDot > lastComma ? ',' : '.'
    if (!GROUPED_BY[group].test(whole) || !/^\d*$/.test(fraction)) return INVALID
    return { value: decimal(whole.replaceAll(group, ''), fraction), issue: null }
  }

  const mark = lastDot >= 0 ? '.' : ','
  const [whole = '', fraction = '', ...more] = text.split(mark)
  if (more.length > 0) {
    if (!GROUPED_BY[mark].test(text)) return INVALID
    return { value: Number(text.replaceAll(mark, '')), issue: null }
  }
  const value = decimal(whole, fraction)
  // One dot before exactly three digits: 1.234 is one and a bit in an English
  // sheet and a good thousand in a German one. A comma there is always the
  // German decimal comma, and no group of thousands starts with a zero.
  if (mark === '.' && /^[1-9]\d{0,2}$/.test(whole) && fraction.length === 3) {
    return { value, issue: 'ambiguous', alternative: Number(whole + fraction) }
  }
  return { value, issue: null }
}

export function parseNumber(value: unknown): ParsedCell<number> {
  if (typeof value === 'number') return Number.isFinite(value) ? { value, issue: null } : INVALID
  if (isEmpty(value)) return EMPTY
  const text = String(value).replace(GROUP_BLANKS, '')
  const sign = text.startsWith('-') ? -1 : 1
  const read = readDigits(text.replace(/^[+-]/, ''))
  if (sign === 1 || read.value === null) return read
  return {
    ...read,
    value: -read.value,
    ...(read.alternative === undefined ? {} : { alternative: -read.alternative }),
  }
}

// ── Dates ───────────────────────────────────────────────────────────────

/** `yyyy-mm-dd` of a real calendar day between 2000 and 2100, else null. */
function isoDay(year: number, month: number, day: number): string | null {
  if (year < 2000 || year > 2100) return null
  // UTC only to ask the calendar; the result carries no time.
  const date = new Date(Date.UTC(year, month - 1, day))
  if (date.getUTCMonth() !== month - 1 || date.getUTCDate() !== day) return null
  return date.toISOString().slice(0, 10)
}

function dated(
  day: string | null,
  ambiguous = false,
  alternative: string | null = null,
): ParsedCell<string> {
  if (day === null) return INVALID
  if (!ambiguous) return { value: day, issue: null }
  return { value: day, issue: 'ambiguous', ...(alternative ? { alternative } : {}) }
}

/**
 * The calendar day of a Date the workbook reader built, in the browser's own
 * calendar, which is the one the reader used.
 */
export function localIsoDate(date: Date): string {
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}

const TIME = String.raw`(?:[T\s]\s*\d{1,2}:\d{2}.*)?$`
const YEAR_FIRST = new RegExp(String.raw`^(\d{4})([-/])(\d{1,2})\2(\d{1,2})${TIME}`)
const COMPACT = /^(\d{4})(\d{2})(\d{2})$/
const DOTTED = new RegExp(String.raw`^(\d{1,2})\.\s*(\d{1,2})\.\s*(\d{4}|\d{2})${TIME}`)
const SLASHED = new RegExp(String.raw`^(\d{1,2})([/-])(\d{1,2})\2(\d{4})${TIME}`)
// Day 0 of the numbers a spreadsheet keeps dates as.
const SERIAL_EPOCH_MS = Date.UTC(1899, 11, 30)
const DAY_MS = 24 * 60 * 60 * 1000

/** Always `yyyy-mm-dd`. The day comes first unless the text says otherwise. */
export function parseDate(value: unknown): ParsedCell<string> {
  if (value instanceof Date) {
    if (Number.isNaN(value.getTime())) return INVALID
    return dated(isoDay(value.getFullYear(), value.getMonth() + 1, value.getDate()))
  }
  if (typeof value === 'number') {
    // A date whose cell lost its format shows as a plain number.
    if (!Number.isInteger(value)) return INVALID
    const date = new Date(SERIAL_EPOCH_MS + value * DAY_MS)
    if (Number.isNaN(date.getTime())) return INVALID
    return dated(isoDay(date.getUTCFullYear(), date.getUTCMonth() + 1, date.getUTCDate()), true)
  }
  if (isEmpty(value)) return EMPTY
  const text = String(value).trim()

  let match = YEAR_FIRST.exec(text)
  if (match) return dated(isoDay(Number(match[1]), Number(match[3]), Number(match[4])))
  match = COMPACT.exec(text)
  if (match) return dated(isoDay(Number(match[1]), Number(match[2]), Number(match[3])))
  match = DOTTED.exec(text)
  if (match) {
    const short = match[3]!.length === 2
    const year = Number(match[3]) + (short ? 2000 : 0)
    return dated(isoDay(year, Number(match[2]), Number(match[1])), short)
  }
  match = SLASHED.exec(text)
  if (match) {
    const [first, second, year] = [Number(match[1]), Number(match[3]), Number(match[4])]
    const dayFirst = isoDay(year, second, first)
    const monthFirst = isoDay(year, first, second)
    if (first > 12 || first === second) return dated(dayFirst)
    if (second > 12) return dated(monthFirst, true)
    return dated(dayFirst, true, monthFirst)
  }
  return INVALID
}
