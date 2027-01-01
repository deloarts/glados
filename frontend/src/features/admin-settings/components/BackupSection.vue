<script setup lang="ts">
/**
 * The backup part of the storage tab, through Ark, the backup service that
 * runs beside Glados: its state and problems, the run at work, the schedule
 * and retention, the encryption and cloud copy (read-only, since they come
 * from Ark's environment) and the kept backups. The tab's toolbar holds the
 * actions, and the backup store what both share.
 */
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import { Permission } from '@/core/auth/permissions'
import { useAppToast } from '@/core/composables/useAppToast'
import { watchLoadingBar } from '@/core/composables/useLoadingBar'
import { usePermissions } from '@/core/composables/usePermissions'
import { formatISODateTime } from '@/core/utils/dates'
import { extractApiError } from '@/core/utils/errors'
import { testBackupCloud } from '../api/backupsApi'
import { useArkLabel } from '../composables/useArkLabel'
import { useBackupStore } from '../stores/backupStore'
import { runProgress, shrunkSources } from '../utils/backups'
import BackupScheduleFields from './BackupScheduleFields.vue'
import BackupTable from './BackupTable.vue'

const { t } = useI18n()
const toast = useAppToast()
const { arkLabel } = useArkLabel()
const { hasPermission } = usePermissions()
const store = useBackupStore()

const canWrite = hasPermission(Permission.WRITE_SETTINGS)

watchLoadingBar(() => store.loading)

const status = computed(() => store.overview?.status ?? null)
const progress = computed(() => (store.run ? runProgress(store.run) : null))
const shrunk = computed(() => {
  const confirmed = store.overview?.sources?.accept_shrink ?? []
  return shrunkSources(status.value?.last_run).filter((id) => !confirmed.includes(id))
})
const cloudTarget = computed(() => {
  const cloud = status.value?.cloud
  if (!cloud) return ''
  const path = [cloud.bucket, cloud.prefix].filter(Boolean).join('/')
  return [cloud.endpoint, path].filter(Boolean).join(' · ')
})

function when(iso: string | null | undefined): string {
  return iso ? formatISODateTime(iso) : t('adminSettings.backup.never')
}

const confirming = ref<string | null>(null)

async function onConfirmShrink(source: string) {
  confirming.value = source
  try {
    await store.confirmShrink(source)
    toast.success(t('adminSettings.backup.shrinkConfirmed'))
  } catch (err) {
    toast.error(t('adminSettings.backup.shrinkFailed'), extractApiError(err) ?? undefined)
  } finally {
    confirming.value = null
  }
}

const testingCloud = ref(false)

async function onTestCloud() {
  testingCloud.value = true
  try {
    const result = await testBackupCloud()
    if (result.ok) toast.success(t('adminSettings.backup.cloudTestSuccess'))
    else toast.error(t('adminSettings.backup.cloudTestFailed'), result.message ?? undefined)
  } catch (err) {
    toast.error(t('adminSettings.backup.cloudTestFailed'), extractApiError(err) ?? undefined)
  } finally {
    testingCloud.value = false
  }
}

onMounted(store.open)
onUnmounted(store.close)
</script>

<template>
  <div class="settings-fields" data-testid="backup-section">
    <p class="section-label">{{ t('adminSettings.backup.title') }}</p>

    <Message v-if="store.failed" severity="error" :closable="false">
      <div class="inline">
        <span>{{ store.error ?? t('adminSettings.backup.loadFailed') }}</span>
        <Button
          :label="t('common.reload')"
          icon="mdi mdi-refresh"
          size="small"
          severity="secondary"
          text
          @click="store.load"
        />
      </div>
    </Message>

    <p v-if="store.overview && !store.overview.enabled" class="hint" data-testid="backup-disabled">
      {{ t('adminSettings.backup.disabled') }}
    </p>

    <template v-if="store.overview && status">
      <Message
        v-if="!status.cloud.enabled"
        severity="warn"
        :closable="false"
        data-testid="backup-no-second-copy"
      >
        {{ t('adminSettings.backup.noSecondCopy') }}
      </Message>

      <Message
        v-for="problem in status.problems"
        :key="problem.code"
        :severity="problem.severity === 'error' ? 'error' : 'warn'"
        :closable="false"
        :data-problem="problem.code"
      >
        {{ problem.message }}
      </Message>

      <Message
        v-for="source in shrunk"
        :key="source"
        severity="warn"
        :closable="false"
        :data-shrunk="source"
      >
        <div class="inline">
          <span>{{ t('adminSettings.backup.shrunk', { source }) }}</span>
          <Button
            :label="t('adminSettings.backup.confirmShrink')"
            icon="mdi mdi-check"
            size="small"
            severity="secondary"
            text
            :disabled="!canWrite"
            :loading="confirming === source"
            @click="onConfirmShrink(source)"
          />
        </div>
      </Message>

      <div class="field-row">
        <span class="field-caption">{{ t('adminSettings.backup.state') }}</span>
        <span class="inline">
          <Tag
            :value="t(`adminSettings.backup.${status.healthy ? 'healthy' : 'unhealthy'}`)"
            :severity="status.healthy ? 'success' : 'danger'"
            data-testid="backup-state"
          />
          <span v-if="status.ark_version" class="hint">Ark {{ status.ark_version }}</span>
        </span>
      </div>

      <div v-if="store.run" class="field-row" data-testid="backup-run">
        <span class="field-caption">{{ arkLabel('triggers', store.run.trigger) }}</span>
        <div v-if="store.running" class="run">
          <ProgressBar
            :mode="progress === null ? 'indeterminate' : 'determinate'"
            :value="progress ?? undefined"
            :show-value="false"
            :aria-label="arkLabel('triggers', store.run.trigger)"
            class="run-bar"
          />
          <span class="hint">
            {{
              store.run.phase
                ? arkLabel('phases', store.run.phase)
                : arkLabel('runStates', store.run.state)
            }}
            <template v-if="progress !== null">({{ progress }}%)</template>
          </span>
        </div>
        <span v-else class="value">
          {{ arkLabel('runStates', store.run.state) }}
          <span v-if="store.run.error_message" class="error">{{ store.run.error_message }}</span>
        </span>
      </div>

      <div class="field-row">
        <span class="field-caption">{{ t('adminSettings.backup.lastRun') }}</span>
        <span v-if="status.last_run" class="value">
          {{ arkLabel('runStates', status.last_run.state) }}
          <span class="hint">
            {{ arkLabel('triggers', status.last_run.trigger) }},
            {{ when(status.last_run.finished ?? status.last_run.started) }}
          </span>
          <span v-if="status.last_run.error_message" class="error">
            {{ status.last_run.error_message }}
          </span>
        </span>
        <span v-else class="value">{{ t('adminSettings.backup.never') }}</span>
      </div>

      <div class="field-row">
        <span class="field-caption">{{ t('adminSettings.backup.lastSuccess') }}</span>
        <span class="value">{{ when(status.last_success) }}</span>
      </div>

      <div class="field-row">
        <span class="field-caption">{{ t('adminSettings.backup.nextRun') }}</span>
        <span class="value">
          {{
            status.paused.paused
              ? t('adminSettings.backup.paused', { until: when(status.paused.until) })
              : when(status.next_run)
          }}
        </span>
      </div>

      <div class="field-row">
        <span class="field-caption">{{ t('adminSettings.backup.lastRestoreTest') }}</span>
        <span v-if="status.last_restore_test_finished" class="inline">
          <Tag
            :value="t(`adminSettings.backup.${status.last_restore_test_ok ? 'passed' : 'failed'}`)"
            :severity="status.last_restore_test_ok ? 'success' : 'danger'"
          />
          <span class="hint">{{ when(status.last_restore_test_finished) }}</span>
        </span>
        <span v-else class="value">{{ t('adminSettings.backup.never') }}</span>
      </div>

      <div class="field-row">
        <span class="field-caption">
          {{ t('adminSettings.backup.sourcesConfirmed') }}
          <span class="hint">{{ t('adminSettings.backup.sourcesConfirmedHint') }}</span>
        </span>
        <span class="value">{{ when(status.sources_confirmed) }}</span>
      </div>

      <div v-if="status.last_restore" class="field-row" data-testid="backup-last-restore">
        <span class="field-caption">{{ t('adminSettings.backup.lastRestore') }}</span>
        <span class="value">
          {{ arkLabel('restoreStates', status.last_restore.state) }}
          <span class="hint">
            {{ status.last_restore.backup }},
            {{ when(status.last_restore.finished ?? status.last_restore.started) }}
          </span>
          <span v-if="status.last_restore.error_message" class="error">
            {{ status.last_restore.error_message }}
          </span>
        </span>
      </div>

      <template v-if="store.draft">
        <Divider />
        <p class="section-label">{{ t('adminSettings.backup.scheduleSection') }}</p>
        <BackupScheduleFields v-model="store.draft" :disabled="!canWrite" />
      </template>

      <Divider />
      <p class="section-label">{{ t('adminSettings.backup.protectionSection') }}</p>
      <p class="hint">{{ t('adminSettings.backup.protectionHint') }}</p>
      <div class="field-row">
        <span class="field-caption">{{ t('adminSettings.backup.encryption') }}</span>
        <span class="value">
          <Tag
            :value="t(`adminSettings.backup.${status.encryption.enabled ? 'encrypted' : 'notEncrypted'}`)"
            :severity="status.encryption.enabled ? 'success' : 'warn'"
            data-testid="backup-encryption"
          />
          <code v-if="status.encryption.recipient">{{ status.encryption.recipient }}</code>
        </span>
      </div>
      <div class="field-row">
        <span class="field-caption">{{ t('adminSettings.backup.cloud') }}</span>
        <span v-if="status.cloud.enabled" class="value">
          <code>{{ cloudTarget }}</code>
          <span v-if="status.cloud.lock_days" class="hint">
            {{ t('adminSettings.backup.cloudLocked', { count: status.cloud.lock_days }) }}
          </span>
          <Button
            :label="t('adminSettings.backup.testCloud')"
            icon="mdi mdi-cloud-check-outline"
            size="small"
            severity="secondary"
            outlined
            :disabled="!canWrite"
            :loading="testingCloud"
            @click="onTestCloud"
          />
        </span>
        <span v-else>
          <Tag :value="t('adminSettings.backup.cloudOff')" severity="warn" />
        </span>
      </div>

      <Divider />
      <p class="section-label">{{ t('adminSettings.backup.list.title') }}</p>
      <BackupTable :backups="store.overview.backups" />
    </template>
  </div>
</template>

<style scoped lang="scss">
.inline {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
}

.value {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--space-1);
  font-size: var(--font-size-sm);
}

.error {
  color: var(--p-red-500);
  overflow-wrap: anywhere;
}

.run {
  display: flex;
  flex-direction: column;
  gap: var(--space-1);
  max-width: 24rem;
}

.run-bar {
  height: 0.5rem;
}

code {
  font-size: var(--font-size-sm);
  overflow-wrap: anywhere;
}
</style>
