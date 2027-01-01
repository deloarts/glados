/** What saveRowsInOrder did: the rows saved, and the row that failed, if any. */
export interface SavedRows<TRow, TResult> {
  saved: TRow[]
  results: TResult[]
  failure: { row: TRow; error: unknown } | null
}

/**
 * Saves the rows of a panel one request after the other and stops at the
 * first that fails. It never rejects, so the panel can drop the saved rows,
 * keep the rest for a retry, and name the one that failed.
 */
export async function saveRowsInOrder<TRow, TResult>(
  rows: readonly TRow[],
  save: (row: TRow) => Promise<TResult>,
): Promise<SavedRows<TRow, TResult>> {
  const saved: TRow[] = []
  const results: TResult[] = []
  // A copy, since the panel may rebuild its rows while the requests run.
  for (const row of rows.slice()) {
    try {
      results.push(await save(row))
    } catch (error) {
      return { saved, results, failure: { row, error } }
    }
    saved.push(row)
  }
  return { saved, results, failure: null }
}

/** The selected demands no saved row covers, which stay in the panel. */
export function withoutSavedDemands<TDemand extends { id: number }>(
  selected: readonly TDemand[],
  saved: readonly { demands: readonly { id: number }[] }[],
): TDemand[] {
  const done = new Set(saved.flatMap((row) => row.demands.map((d) => d.id)))
  return selected.filter((d) => !done.has(d.id))
}
