<script setup lang="ts">
/** The backups Ark keeps, read-only, each with the way to restore it. */
import { ref } from 'vue'
import { storeToRefs } from 'pinia'
import { useI18n } from 'vue-i18n'

import { TABLE_DEFAULT_ROWS, TABLE_ROWS_PER_PAGE_OPTIONS } from '@/core/constants/table'
import { useLayoutStore } from '@/core/stores/layoutStore'
import { formatBytes } from '@/core/utils/bytes'
import { formatDateTimeOrDash } from '@/core/utils/dates'
import { getEmptyPlaceholder } from '@/core/utils/emptyValue'
import EmptyState from '@/shared/components/EmptyState.vue'
import { useArkLabel } from '../composables/useArkLabel'
import type { ArkBackup } from '../types/backupTypes'
import BackupRestoreDialog from './BackupRestoreDialog.vue'

defineProps<{ backups: ArkBackup[] }>()

const { t } = useI18n()
const { arkLabel } = useArkLabel()
const { isTableGridlinesEnabled, isTableStripedEnabled } = storeToRefs(useLayoutStore())

const first = ref(0)
const restoreOf = ref<ArkBackup | null>(null)

const CHECKS = [
  { key: 'encrypted', icon: 'mdi-lock-outline' },
  { key: 'verified', icon: 'mdi-shield-check-outline' },
  { key: 'restore_tested', icon: 'mdi-backup-restore' },
  { key: 'in_cloud', icon: 'mdi-cloud-check-outline' },
] as const
</script>

<template>
  <DataTable
    v-model:first="first"
    :value="backups"
    data-key="id"
    size="small"
    paginator
    always-show-paginator
    :rows="TABLE_DEFAULT_ROWS"
    :rows-per-page-options="TABLE_ROWS_PER_PAGE_OPTIONS"
    :show-gridlines="isTableGridlinesEnabled"
    :striped-rows="isTableStripedEnabled"
  >
    <template #empty>
      <EmptyState :message="t('adminSettings.backup.list.empty')" />
    </template>
    <Column header="#" header-style="width: 3rem" body-class="row-number">
      <template #body="{ index }: { index: number }">{{ index + 1 }}</template>
    </Column>
    <Column :header="t('adminSettings.backup.list.created')" class="column-fit">
      <template #body="{ data }: { data: ArkBackup }">
        {{ formatDateTimeOrDash(data.created) }}
      </template>
    </Column>
    <Column :header="t('adminSettings.backup.list.kind')" class="column-fit">
      <template #body="{ data }: { data: ArkBackup }">
        {{ arkLabel('triggers', data.trigger) }}
      </template>
    </Column>
    <Column :header="t('adminSettings.backup.list.revision')" class="column-fit">
      <template #body="{ data }: { data: ArkBackup }">
        {{ data.revision ?? getEmptyPlaceholder() }}
      </template>
    </Column>
    <Column :header="t('adminSettings.backup.list.databaseSize')" class="column-fit">
      <template #body="{ data }: { data: ArkBackup }">
        {{ data.dump_bytes === null ? getEmptyPlaceholder() : formatBytes(data.dump_bytes) }}
      </template>
    </Column>
    <Column :header="t('adminSettings.backup.list.files')" class="column-fit">
      <template #body="{ data }: { data: ArkBackup }">
        {{ data.files ?? getEmptyPlaceholder() }}
      </template>
    </Column>
    <Column :header="t('adminSettings.backup.list.checks')" class="column-fit">
      <template #body="{ data }: { data: ArkBackup }">
        <span class="checks">
          <template v-for="check in CHECKS" :key="check.key">
            <i
              v-if="data[check.key]"
              v-tooltip.top="t(`adminSettings.backup.checks.${check.key}`)"
              role="img"
              :aria-label="t(`adminSettings.backup.checks.${check.key}`)"
              :class="['mdi', check.icon]"
            />
          </template>
        </span>
      </template>
    </Column>
    <Column class="column-fit">
      <template #body="{ data }: { data: ArkBackup }">
        <Button
          :label="t('adminSettings.backup.list.howToRestore')"
          icon="mdi mdi-restore"
          size="small"
          severity="secondary"
          text
          @click="restoreOf = data"
        />
      </template>
    </Column>
    <Column />
  </DataTable>

  <BackupRestoreDialog v-model="restoreOf" />
</template>

<style scoped lang="scss">
.checks {
  display: inline-flex;
  gap: var(--space-2);
  color: var(--p-text-muted-color);
}
</style>
