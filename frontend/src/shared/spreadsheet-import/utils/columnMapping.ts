import { normalizeColumnName } from './columnNames'
import { localIsoDate, parseDate, parseNumber } from './parseCell'

import type {
  ColumnMapping,
  DataImportProfile,
  ImportCellIssue,
  ImportFieldSpec,
} from '../types/spreadsheetImport'
import type { ParsedCell } from './parseCell'

/**
 * Maps each field to a header by the column names of the import profile. A
 * field maps only when exactly one unused header carries one of its names;
 * two candidates are ambiguous and left for the user rather than guessed.
 */
export function autoMapColumns<K extends string>(
  headers: string[],
  fields: ImportFieldSpec<K>[],
  profile: DataImportProfile,
): ColumnMapping<K> {
  const namesByField = new Map(
    profile.fields.map((f) => [f.key, new Set(f.column_names.map(normalizeColumnName))]),
  )
  const usedHeaders = new Set<string>()
  const mapping = {} as ColumnMapping<K>

  for (const field of fields) {
    const names = namesByField.get(field.payloadKey) ?? new Set<string>()
    const candidates = headers.filter(
      (h) => !usedHeaders.has(h) && names.has(normalizeColumnName(h)),
    )
    if (candidates.length === 1) {
      mapping[field.key] = candidates[0]!
      usedHeaders.add(candidates[0]!)
    } else {
      mapping[field.key] = null
    }
  }

  return mapping
}

/** True when every always-required field has a column. */
export function hasRequiredColumns<K extends string>(
  mapping: ColumnMapping<K>,
  fields: ImportFieldSpec<K>[],
): boolean {
  return fields.filter((f) => f.alwaysRequired).every((f) => !!mapping[f.key])
}

export function toNumber(value: unknown): number | null {
  return parseNumber(value).value
}

export function toText(value: unknown): string | null {
  if (value === null || value === undefined) return null
  const text = value instanceof Date ? localIsoDate(value) : String(value).trim()
  return text.length > 0 ? text : null
}

export function toDateString(value: unknown): string | null {
  return parseDate(value).value
}

function read(value: unknown, kind: ImportFieldSpec<string>['kind']): ParsedCell<unknown> {
  switch (kind) {
    case 'number':
      return parseNumber(value)
    case 'date':
      return parseDate(value)
    default:
      return { value: toText(value), issue: null }
  }
}

/**
 * Reads each sheet row's mapped cells by their field's `kind` and hands the
 * resulting {fieldKey: value} bag to the import's own buildRow(), the one
 * place where the import shapes its payload row. A cell with two readings or
 * none comes back as an issue next to the row.
 */
export function buildCheckedRows<K extends string, TRow>(
  rawRows: Record<string, unknown>[],
  mapping: ColumnMapping<K>,
  spec: { fields: ImportFieldSpec<K>[]; buildRow(values: Record<K, unknown>): TRow },
): { data: TRow; issues: ImportCellIssue[] }[] {
  return rawRows.map((raw) => {
    const values = {} as Record<K, unknown>
    const issues: ImportCellIssue[] = []
    for (const field of spec.fields) {
      const header = mapping[field.key]
      const cell = header ? raw[header] : null
      const parsed = read(cell, field.kind)
      values[field.key] = parsed.value
      if (!parsed.issue) continue
      issues.push({
        payloadKey: field.payloadKey,
        fieldKey: field.key,
        kind: field.kind === 'date' ? 'date' : 'number',
        issue: parsed.issue,
        raw: String(cell),
        required: field.alwaysRequired === true,
        value: parsed.value as string | number | null,
        ...(parsed.alternative === undefined
          ? {}
          : { alternative: parsed.alternative as string | number }),
      })
    }
    return { data: spec.buildRow(values), issues }
  })
}

/** The rows of buildCheckedRows without their issues. */
export function buildRowsFromMapping<K extends string, TRow>(
  rawRows: Record<string, unknown>[],
  mapping: ColumnMapping<K>,
  spec: { fields: ImportFieldSpec<K>[]; buildRow(values: Record<K, unknown>): TRow },
): TRow[] {
  return buildCheckedRows(rawRows, mapping, spec).map((row) => row.data)
}
