import type { Schemas } from '@/core/api/generated'

export type BackupOverview = Schemas['BackupOverviewResult']

export type BackupConfig = Schemas['BackupConfigResult']

export type UpdateBackupConfigCommand = Schemas['UpdateBackupConfigRequest']

export type ArkBackup = Schemas['ArkBackupResult']

export type ArkRun = Schemas['ArkRunResult']

export type ArkRunTrigger = Schemas['ArkRunTrigger']

export type ArkCloudTestResult = Schemas['ArkCloudTestResult']
