<script setup lang="ts">
/**
 * Explains how to restore one backup and fills in the stack variables for
 * it. The dialog only explains: a restore replaces the database Glados runs
 * on, so Ark's own restore service does it on the server.
 */
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import { useClipboard } from '@/core/composables/useClipboard'
import { formatDateTimeOrDash } from '@/core/utils/dates'
import type { ArkBackup } from '../types/backupTypes'
import { restoreVariables } from '../utils/backups'

const backup = defineModel<ArkBackup | null>({ required: true })

const { t } = useI18n()
const { copyToClipboard } = useClipboard()

const visible = computed({
  get: () => backup.value !== null,
  set: (open: boolean) => {
    if (!open) backup.value = null
  },
})

// Computed once per opened backup, so the request time is the moment the
// dialog opened.
const variables = computed(() =>
  backup.value
    ? restoreVariables(backup.value.id, new Date()).map(({ name, value }) => `${name}=${value}`)
    : [],
)
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    :header="t('adminSettings.backup.restore.title')"
    :style="{ width: 'var(--dialog-width-md)' }"
  >
    <div v-if="backup" class="restore">
      <p>
        {{ t('adminSettings.backup.restore.intro', { created: formatDateTimeOrDash(backup.created) }) }}
      </p>
      <ol>
        <li>
          {{ t('adminSettings.backup.restore.setVariables') }}
          <div v-for="line in variables" :key="line" class="variable">
            <code>{{ line }}</code>
            <Button
              v-tooltip.top="t('common.copy')"
              :aria-label="`${t('common.copy')}: ${line}`"
              icon="mdi mdi-content-copy"
              size="small"
              severity="secondary"
              text
              @click="copyToClipboard(line)"
            />
          </div>
          <p class="hint">{{ t('adminSettings.backup.restore.variablesHint') }}</p>
          <Message v-if="backup.encrypted" severity="warn" :closable="false">
            {{ t('adminSettings.backup.restore.encryptedHint') }}
          </Message>
        </li>
        <li>{{ t('adminSettings.backup.restore.updateStack') }}</li>
        <li>{{ t('adminSettings.backup.restore.restartBackend') }}</li>
        <li>{{ t('adminSettings.backup.restore.removeVariables') }}</li>
      </ol>
    </div>
    <template #footer>
      <Button :label="t('common.close')" severity="secondary" text @click="visible = false" />
    </template>
  </Dialog>
</template>

<style scoped lang="scss">
.restore {
  p {
    margin: 0 0 var(--space-3);
  }

  ol {
    display: flex;
    flex-direction: column;
    gap: var(--space-3);
    margin: 0;
    padding-left: var(--space-5);
  }

  .hint {
    margin: var(--space-2) 0;
  }
}

.variable {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-2);
  margin-top: var(--space-1);
  padding: var(--space-1) var(--space-2);
  border-radius: var(--p-content-border-radius);
  background: var(--p-content-hover-background);

  code {
    font-size: var(--font-size-sm);
    overflow-wrap: anywhere;
  }
}
</style>
