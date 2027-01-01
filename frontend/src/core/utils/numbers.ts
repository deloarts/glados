import { localeTag } from './dates'
import { getEmptyPlaceholder } from './emptyValue'
import type { AppLocale } from '@/core/i18n'

/**
 * Renders a number with at most one decimal place, dropping a trailing
 * zero so whole values stay whole (5 → "5", not "5.0").
 *
 * Masses and minute figures all arrive from the backend as
 * floats, so without this a value that is conceptually "4" can render as
 * 4.000000000000001, and an apportioned per-piece estimate as
 * 2.3333333333333335.
 *
 * The separators follow the UI language ("2,5" in German), or `locale` when
 * the text is for a reader with another language, such as a supplier mail.
 */
export function formatDecimal(
  value: number | null | undefined,
  fallback?: string,
  locale?: AppLocale,
): string {
  return formatRounded(value, 1, fallback, locale)
}

/**
 * Renders a quantity with up to three decimals, as many as a quantity input
 * takes, so 0.125 kg does not read as 0.1. Trailing zeros and float noise are
 * dropped as in `formatDecimal`.
 */
export function formatQuantity(
  value: number | null | undefined,
  fallback?: string,
  locale?: AppLocale,
): string {
  return formatRounded(value, 3, fallback, locale)
}

function formatRounded(
  value: number | null | undefined,
  digits: number,
  fallback?: string,
  locale?: AppLocale,
): string {
  const empty = fallback ?? getEmptyPlaceholder()
  if (value === null || value === undefined || !Number.isFinite(value)) return empty
  const scale = 10 ** digits
  const rounded = withoutNegativeZero(Math.round(value * scale) / scale)
  return new Intl.NumberFormat(localeTag(locale), { maximumFractionDigits: digits }).format(rounded)
}

export function roundTo(value: number, digits: number): number {
  return Number(value.toFixed(digits))
}

/** `value` with a negative zero turned into 0, so it never renders as "-0". */
export function withoutNegativeZero(value: number): number {
  return value === 0 ? 0 : value
}
