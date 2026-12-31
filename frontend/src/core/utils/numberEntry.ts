import { localeTag } from './dates'

/** The sign between whole and fraction in the language of the app. */
export function decimalSign(locale: string = localeTag()): ',' | '.' {
  const part = new Intl.NumberFormat(locale).formatToParts(1.5).find((p) => p.type === 'decimal')
  return part?.value === ',' ? ',' : '.'
}

/**
 * Rewrites a pasted number so that `sign` is its decimal sign, or returns
 * null when it cannot be read one way only. A paste often comes from a
 * program in the other language: "2,5" in an English field is two and a half.
 * Groups of exactly three digits stay thousands, as the field itself would
 * show them, unless the first one starts with a zero: "0,125" is an eighth.
 */
export function readPastedNumber(text: string, sign: ',' | '.'): string | null {
  const other = sign === ',' ? '.' : ','
  if (!text.includes(other)) return text
  const [whole = '', ...fractions] = text.split(sign)
  const groups = whole.split(other)
  const grouped =
    fractions.length <= 1 &&
    !fractions.some((f) => f.includes(other)) &&
    /^\D*[1-9]\d{0,2}$/.test(groups[0] ?? '') &&
    groups.slice(1).every((g, i, all) => (i < all.length - 1 ? /^\d{3}$/ : /^\d{3}\D*$/).test(g))
  if (grouped) return text.replaceAll(other, '')
  const foreignGroups = text.split(other)
  if (foreignGroups.length === 2 && !text.includes(sign)) return text.replace(other, sign)
  return null
}
