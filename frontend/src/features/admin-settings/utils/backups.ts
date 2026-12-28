import type { ArkRun } from '../types/backupTypes'

/** Whether Ark still works on a run, so its progress is worth asking for. */
export function isRunActive(run: ArkRun | null | undefined): boolean {
  return run?.state === 'queued' || run?.state === 'running'
}

/**
 * The share of a run that is done, from 0 to 100, or null while Ark has not
 * counted the work yet. Files count first, since a run spends its time on
 * them, and bytes stand in when Ark reports only those.
 */
export function runProgress(run: ArkRun): number | null {
  if (!isRunActive(run)) return 100
  const progress = run.progress
  if (!progress) return null
  const counts = [
    { done: progress.files_done, total: progress.files_total },
    { done: progress.bytes_done, total: progress.bytes_total },
  ]
  for (const { done, total } of counts) {
    if (done !== null && total !== null && total > 0) {
      return Math.min(100, Math.round((done / total) * 100))
    }
  }
  return null
}

/** The sources the run found much smaller than before, each one once. */
export function shrunkSources(run: ArkRun | null | undefined): string[] {
  const ids = (run?.issues ?? []).flatMap((issue) =>
    issue.code === 'source_shrunk' && issue.source ? [issue.source] : [],
  )
  return [...new Set(ids)]
}

export interface StackVariable {
  name: string
  value: string
}

/**
 * The stack variables that ask Ark's restore service for one backup: its id
 * twice, as Ark requires, the UTC time to the minute that identifies the
 * request, and the compose profile that enables the service.
 */
export function restoreVariables(backupId: string, now: Date): StackVariable[] {
  return [
    { name: 'ARK_RESTORE_BACKUP', value: backupId },
    { name: 'ARK_RESTORE_CONFIRM', value: backupId },
    { name: 'ARK_RESTORE_REQUEST', value: `${now.toISOString().slice(0, 16)}Z` },
    { name: 'COMPOSE_PROFILES', value: 'ark-restore' },
  ]
}
