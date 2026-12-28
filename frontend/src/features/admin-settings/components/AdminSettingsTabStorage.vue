<script setup lang="ts">
import { computed, reactive, ref, useId, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useAppToast } from '@/core/composables/useAppToast'

import { useAdminSettingsStore } from '../stores/adminSettingsStore'
import { useBackupStore } from '../stores/backupStore'
import { usePermissions } from '@/core/composables/usePermissions'
import { Permission } from '@/core/auth/permissions'
import { useSettingsSave } from '../composables/useSettingsSave'
import { extractApiError } from '@/core/utils/errors'
import { useMissingPermission } from '@/shared/composables/useMissingPermission'
import type { StorageProvider } from '../types/adminSettingsTypes'
import type { ArkRunTrigger } from '../types/backupTypes'
import AdminSettingsTabShell from './AdminSettingsTabShell.vue'
import BackupSection from './BackupSection.vue'

const { t } = useI18n()
// Prefixes the ids that tie each label to its control.
const uid = useId()
const appToast = useAppToast()
const store = useAdminSettingsStore()
const backupStore = useBackupStore()
const { hasPermission } = usePermissions()
const { missing } = useMissingPermission()

const canWrite = hasPermission(Permission.WRITE_SETTINGS)

// The provider and its connection are read-only: the connection comes from
// the server environment, and the provider cannot change until a later
// version brings the background move.
const provider = computed<StorageProvider>(() => store.settings?.storage?.provider ?? 'local')
const connection = computed(() => store.settings?.storage?.connection ?? null)
// The S3 rows matter once the provider is S3 or an endpoint is set.
const showS3 = computed(() => provider.value === 's3' || !!connection.value?.endpoint_url)

interface Form {
  enabled: boolean
  backup_enabled: boolean
  backup_path: string
  backup_cron: string
  backup_retention_count: number
  disk_warning_percent: number
}

const form = reactive<Form>({
  enabled: false,
  backup_enabled: false,
  backup_path: '',
  backup_cron: '',
  backup_retention_count: 7,
  // Mirrors the backend's server_default; this form briefly renders it
  // before store.settings hydrates it via the watch below.
  disk_warning_percent: 90,
})

watch(
  () => store.settings?.storage,
  (s) => {
    if (!s) return
    form.enabled = s.enabled
    form.backup_enabled = s.backup_enabled
    form.backup_path = s.backup_path ?? ''
    form.backup_cron = s.backup_cron ?? ''
    form.backup_retention_count = s.backup_retention_count
    form.disk_warning_percent = s.disk_warning_percent
  },
  { immediate: true },
)

function buildCommand() {
  return {
    provider: provider.value,
    enabled: form.enabled,
    backup_enabled: form.backup_enabled,
    backup_path: form.backup_path.trim() || null,
    backup_cron: form.backup_cron.trim() || null,
    backup_retention_count: form.backup_retention_count,
    disk_warning_percent: form.disk_warning_percent,
  }
}

const { saving, onSave } = useSettingsSave(async () => {
  await store.saveStorage(buildCommand())
  await backupStore.saveDraft()
})

const RUN_BUTTONS = [
  { trigger: 'manual', icon: 'mdi mdi-database-arrow-down-outline' },
  { trigger: 'restore-test', icon: 'mdi mdi-backup-restore' },
  { trigger: 'verify', icon: 'mdi mdi-shield-check-outline' },
] as const satisfies readonly { trigger: ArkRunTrigger; icon: string }[]

const arkStatus = computed(() => backupStore.overview?.status ?? null)
const starting = ref<ArkRunTrigger | null>(null)

function runBlocked(trigger: ArkRunTrigger): boolean {
  if (!canWrite || backupStore.running || starting.value !== null) return true
  return trigger === 'manual' && !!arkStatus.value?.paused.paused
}

async function onStartRun(trigger: ArkRunTrigger) {
  starting.value = trigger
  try {
    await backupStore.start(trigger)
    appToast.success(t('adminSettings.backup.runStarted'))
  } catch (err) {
    appToast.error(t('adminSettings.backup.runFailed'), extractApiError(err) ?? undefined)
  } finally {
    starting.value = null
  }
}

const testing = ref(false)

async function onTest() {
  testing.value = true
  try {
    await store.testStorage()
    appToast.success(t('adminSettings.storage.testSuccess'))
  } catch (err) {
    const detail = extractApiError(err) ?? t('adminSettings.errors.unknown')
    appToast.error(t('adminSettings.storage.testFailed'), detail)
  } finally {
    testing.value = false
  }
}
</script>

<template>
  <AdminSettingsTabShell>
    <template #controls>
      <Toolbar>
        <template #start>
          <Button
            :label="t('common.save')"
            icon="mdi mdi-content-save"
            text
            severity="contrast"
            :loading="saving"
            :disabled="!canWrite"
            @click="onSave"
          />
          <Button
            :label="t('adminSettings.storage.testConnection')"
            icon="mdi mdi-connection"
            severity="contrast"
            text
            :loading="testing"
            :disabled="!canWrite"
            @click="onTest"
          />
          <template v-if="arkStatus">
            <Divider layout="vertical" />
            <span
              v-for="button in RUN_BUTTONS"
              :key="button.trigger"
              v-tooltip.bottom="missing(Permission.WRITE_SETTINGS)"
            >
              <Button
                :label="t(`adminSettings.backup.start.${button.trigger}`)"
                :icon="button.icon"
                severity="contrast"
                text
                :loading="starting === button.trigger"
                :disabled="runBlocked(button.trigger)"
                @click="onStartRun(button.trigger)"
              />
            </span>
          </template>
        </template>
      </Toolbar>
    </template>

    <div class="settings-fields">
      <p class="section-label">{{ t('adminSettings.storage.connectionSection') }}</p>
      <div class="field-row field-row--toggle">
        <label :for="`${uid}-enabled`">{{ t('adminSettings.storage.enabled') }}</label>
        <ToggleSwitch v-model="form.enabled" :input-id="`${uid}-enabled`" :disabled="!canWrite" />
      </div>

      <div class="field-row">
        <span class="field-caption">
          {{ t('adminSettings.storage.provider') }}
          <span class="hint">{{ t('adminSettings.storage.providerHint') }}</span>
        </span>
        <span class="readonly-value" data-testid="storage-provider">
          {{ t(`adminSettings.storage.providers.${provider}`) }}
          <span class="hint">{{ t(`adminSettings.storage.providerInfo.${provider}`) }}</span>
        </span>
      </div>

      <template v-if="connection">
        <p class="field-hint">{{ t('adminSettings.storage.connectionHint') }}</p>
        <div data-testid="storage-connection" class="settings-fields">
          <div class="field-row">
            <span class="field-caption">{{ t('adminSettings.storage.localDir') }}</span>
            <code>{{ connection.local_dir }}</code>
          </div>
          <template v-if="showS3">
            <div class="field-row">
              <span class="field-caption">{{ t('adminSettings.storage.endpoint') }}</span>
              <code>{{ connection.endpoint_url ?? t('adminSettings.storage.notSet') }}</code>
            </div>
            <div class="field-row">
              <span class="field-caption">{{ t('adminSettings.storage.bucket') }}</span>
              <code>{{ connection.bucket }}</code>
            </div>
            <div class="field-row">
              <span class="field-caption">{{ t('adminSettings.storage.region') }}</span>
              <code>{{ connection.region }}</code>
            </div>
            <div class="field-row">
              <span class="field-caption">{{ t('adminSettings.storage.accessKey') }}</span>
              <code>{{ connection.access_key ?? t('adminSettings.storage.notSet') }}</code>
            </div>
            <div class="field-row">
              <span class="field-caption">{{ t('adminSettings.storage.secretKey') }}</span>
              <span>
                <Tag
                  :value="
                    connection.secret_configured
                      ? t('adminSettings.storage.secretConfigured')
                      : t('adminSettings.storage.secretMissing')
                  "
                  :severity="connection.secret_configured ? 'success' : 'secondary'"
                  data-testid="storage-secret-state"
                />
              </span>
            </div>
          </template>
        </div>
      </template>

      <Divider />

      <p class="section-label">{{ t('adminSettings.storage.backupSection') }}</p>
      <div class="field-row field-row--toggle">
        <label :for="`${uid}-backup-enabled`">{{ t('adminSettings.storage.backupEnabled') }}</label>
        <ToggleSwitch v-model="form.backup_enabled" :input-id="`${uid}-backup-enabled`" :disabled="!canWrite" />
      </div>

      <div class="field-row">
        <label :for="`${uid}-backup-path`">
          {{ t('adminSettings.storage.backupPath') }}
          <span class="hint">{{ t(`adminSettings.storage.hints.backupPath.${provider}`) }}</span>
        </label>
        <InputText
          v-model="form.backup_path"
          :id="`${uid}-backup-path`"
          :disabled="!canWrite || !form.backup_enabled"
        />
      </div>

      <div class="field-row">
        <label :for="`${uid}-backup-cron`">
          {{ t('adminSettings.storage.backupCron') }}
          <span class="hint">{{ t('adminSettings.storage.hints.backupCron') }}</span>
        </label>
        <InputText
          v-model="form.backup_cron"
          :id="`${uid}-backup-cron`"
          :disabled="!canWrite || !form.backup_enabled"
          placeholder="0 2 * * *"
        />
      </div>

      <div class="field-row">
        <label :for="`${uid}-backup-retention-count`">
          {{ t('adminSettings.storage.backupRetentionCount') }}
          <span class="hint">{{ t('adminSettings.storage.hints.backupRetentionCount') }}</span>
        </label>
        <InputNumber
          v-model="form.backup_retention_count"
          :input-id="`${uid}-backup-retention-count`"
          :disabled="!canWrite || !form.backup_enabled"
          :min="1"
          :use-grouping="false"
        />
      </div>

      <div class="field-row">
        <label :for="`${uid}-disk-warning-percent`">
          {{ t('adminSettings.storage.diskWarningPercent') }}
          <span class="hint">{{ t('adminSettings.storage.diskWarningPercentHint') }}</span>
        </label>
        <InputNumber
          v-model="form.disk_warning_percent"
          :input-id="`${uid}-disk-warning-percent`"
          :disabled="!canWrite"
          :min="0"
          :max="100"
          suffix=" %"
          :use-grouping="false"
        />
      </div>

      <Divider />

      <BackupSection />
    </div>
  </AdminSettingsTabShell>

</template>

<style scoped lang="scss">
.field-row {
  flex-direction: column;
  align-items: flex-start;
}

.readonly-value {
  display: flex;
  flex-direction: column;
  gap: var(--space-1);
  font-size: var(--font-size-sm);
}

code {
  font-size: var(--font-size-sm);
  overflow-wrap: anywhere;
}
</style>
