import { webApi } from '@/core/api/webRequest'
import type {
  ArkCloudTestResult,
  ArkRun,
  ArkRunTrigger,
  BackupConfig,
  BackupOverview,
  UpdateBackupConfigCommand,
} from '../types/backupTypes'

/** The state, settings, recent runs and backups of Ark, the backup service. */
export async function getBackupOverview(): Promise<BackupOverview> {
  return webApi.get('/admin/settings/backups')
}

export async function updateBackupConfig(cmd: UpdateBackupConfigCommand): Promise<BackupConfig> {
  return webApi.put('/admin/settings/backups/config', { body: cmd })
}

/** Starts a backup, a restore test or a verification, which then runs in Ark. */
export async function startBackupRun(trigger: ArkRunTrigger): Promise<ArkRun> {
  return webApi.post('/admin/settings/backups/runs', { body: { trigger } })
}

export async function getBackupRun(runId: string): Promise<ArkRun> {
  return webApi.get('/admin/settings/backups/runs/{run_id}', { path: { run_id: runId } })
}

/** Confirms that a source holds far fewer files on purpose. */
export async function acceptSourceShrink(sourceId: string): Promise<void> {
  await webApi.post('/admin/settings/backups/sources/{source_id}/accept-shrink', {
    path: { source_id: sourceId },
  })
}

export async function testBackupCloud(): Promise<ArkCloudTestResult> {
  return webApi.post('/admin/settings/backups/cloud/test')
}
