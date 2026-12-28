import type { ArkBackup, ArkRun, BackupOverview } from '@/features/admin-settings/types/backupTypes'

type ArkStatus = NonNullable<BackupOverview['status']>

export function makeArkRun(overrides: Partial<ArkRun> = {}): ArkRun {
  return {
    id: '2026-12-13T03:00:00Z',
    trigger: 'manual',
    state: 'running',
    phase: 'copying',
    started: '2026-12-13T03:00:00Z',
    finished: null,
    error_code: null,
    error_message: null,
    files_total: null,
    files_new: null,
    dump_bytes: null,
    restore_test: null,
    cloud: null,
    issues: [],
    progress: null,
    ...overrides,
  }
}

export function makeArkBackup(overrides: Partial<ArkBackup> = {}): ArkBackup {
  return {
    id: '2026-12-12T03-00-00Z-scheduled',
    trigger: 'scheduled',
    created: '2026-12-12T03:00:00Z',
    revision: 'abc123',
    dump_bytes: 2048,
    encrypted: false,
    files: 12,
    restore_tested: false,
    verified: true,
    in_cloud: false,
    ...overrides,
  }
}

export function makeArkStatus(overrides: Partial<ArkStatus> = {}): ArkStatus {
  return {
    ark_version: '0.1.1',
    configured: true,
    healthy: true,
    problems: [],
    running: null,
    last_run: null,
    last_success: null,
    last_restore_test_finished: null,
    last_restore_test_ok: null,
    last_restore: null,
    paused: { paused: false, since: null, until: null, reason: null, run_in_progress: false },
    sources_confirmed: null,
    next_run: null,
    encryption: { enabled: false, recipient: null },
    cloud: { enabled: false, endpoint: null, bucket: null, prefix: null, lock_days: null },
    ...overrides,
  }
}

/** What the server answers with Ark set up; `status` overrides single status fields. */
export function makeBackupOverview(
  status: Partial<ArkStatus> = {},
  overrides: Partial<BackupOverview> = {},
): BackupOverview {
  return {
    enabled: true,
    status: makeArkStatus(status),
    config: {
      hour_utc: 3,
      keep_days: 14,
      keep_min: 7,
      pre_migration_revisions: 5,
      restore_weekday: 7,
    },
    sources: { generation: 1, received: null, confirmed: null, accept_shrink: [], sources: [] },
    runs: [],
    backups: [],
    ...overrides,
  }
}
