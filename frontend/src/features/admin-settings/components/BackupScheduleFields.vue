<script setup lang="ts">
/** The schedule and retention of the backups, saved with the rest of the tab. */
import { computed, useId } from 'vue'
import { useI18n } from 'vue-i18n'

import { weekdayName } from '@/core/utils/dates'
import type { BackupConfig } from '../types/backupTypes'

defineProps<{ disabled: boolean }>()
const config = defineModel<BackupConfig>({ required: true })

const { t, locale } = useI18n()
const uid = useId()

const HOURS = Array.from({ length: 24 }, (_, hour) => ({
  value: hour,
  label: `${String(hour).padStart(2, '0')}:00 UTC`,
}))

const weekdays = computed(() => {
  void locale.value
  // 1 January 2024 was a Monday, which Ark counts as day 1.
  return [1, 2, 3, 4, 5, 6, 7].map((day) => ({
    value: day,
    label: weekdayName(new Date(2024, 0, day), 'long'),
  }))
})

// The limits are the ones Ark itself accepts.
const NUMBER_FIELDS = [
  { key: 'keep_days', text: 'keepDays', min: 3, max: 3650 },
  { key: 'keep_min', text: 'keepMin', min: 3, max: 365 },
  { key: 'pre_migration_revisions', text: 'revisions', min: 1, max: 100 },
] as const

function set(key: keyof BackupConfig, value: number): void {
  config.value = { ...config.value, [key]: value }
}
</script>

<template>
  <div class="field-row">
    <label :id="`${uid}-hour-label`" :for="`${uid}-hour`">
      {{ t('adminSettings.backup.hour') }}
    </label>
    <Select
      :model-value="config.hour_utc"
      :input-id="`${uid}-hour`"
      :aria-labelledby="`${uid}-hour-label`"
      :options="HOURS"
      option-label="label"
      option-value="value"
      :disabled="disabled"
      @update:model-value="set('hour_utc', $event)"
    />
  </div>

  <div v-for="field in NUMBER_FIELDS" :key="field.key" class="field-row">
    <label :for="`${uid}-${field.key}`">
      {{ t(`adminSettings.backup.${field.text}`) }}
      <span class="hint">{{ t(`adminSettings.backup.${field.text}Hint`) }}</span>
    </label>
    <InputNumber
      :model-value="config[field.key]"
      :input-id="`${uid}-${field.key}`"
      :disabled="disabled"
      :min="field.min"
      :max="field.max"
      :allow-empty="false"
      :use-grouping="false"
      @update:model-value="set(field.key, $event)"
    />
  </div>

  <div class="field-row">
    <label :id="`${uid}-weekday-label`" :for="`${uid}-weekday`">
      {{ t('adminSettings.backup.restoreDay') }}
      <span class="hint">{{ t('adminSettings.backup.restoreDayHint') }}</span>
    </label>
    <Select
      :model-value="config.restore_weekday"
      :input-id="`${uid}-weekday`"
      :aria-labelledby="`${uid}-weekday-label`"
      :options="weekdays"
      option-label="label"
      option-value="value"
      :disabled="disabled"
      @update:model-value="set('restore_weekday', $event)"
    />
  </div>
</template>
