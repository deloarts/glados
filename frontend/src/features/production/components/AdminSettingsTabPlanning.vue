<script setup lang="ts">
import { computed, reactive, useId, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { AdminSettingsTabShell, useAdminSettingsStore, useSettingsSave } from '@/features/admin-settings'
import { usePermissions } from '@/core/composables/usePermissions'
import { Permission } from '@/core/auth/permissions'
import { formatISODateTime } from '@/core/utils/dates'
import { getEmptyPlaceholder } from '@/core/utils/emptyValue'

// The planning features that work next to the scheduler: how far ahead the
// nightly baseline records, how long recorded plans are kept, from when the
// booking quality view counts bookings, and how the lot promise measures its
// buffer and reports it in the morning digest. The booking quality start is
// set once and only shown.
const { t } = useI18n()
// Prefixes the ids that tie each label to its control.
const uid = useId()
const store = useAdminSettingsStore()
const { hasPermission } = usePermissions()

const canWrite = hasPermission(Permission.WRITE_SETTINGS)

interface Form {
  commit_horizon_working_days: number
  plan_retention_days: number
  buffer_margin_working_days: number
  promise_hysteresis_minutes: number
  default_material_lead_days: number
  digest_mail_enabled: boolean
  // HH:MM in the tenant's time, as the backend stores it.
  digest_time: string
}

const form = reactive<Form>({
  commit_horizon_working_days: 5,
  plan_retention_days: 400,
  buffer_margin_working_days: 2,
  promise_hysteresis_minutes: 120,
  default_material_lead_days: 10,
  digest_mail_enabled: false,
  digest_time: '06:00',
})

// The time picker works on a Date; only its hours and minutes count.
const digestTime = computed<Date>({
  get: () => {
    const [hours, minutes] = form.digest_time.split(':').map(Number)
    const value = new Date()
    value.setHours(hours ?? 6, minutes ?? 0, 0, 0)
    return value
  },
  set: (value) => {
    if (!value) return
    const pad = (n: number) => String(n).padStart(2, '0')
    form.digest_time = `${pad(value.getHours())}:${pad(value.getMinutes())}`
  },
})

watch(
  () => store.settings?.planning,
  (p) => {
    if (!p) return
    form.commit_horizon_working_days = p.commit_horizon_working_days
    form.plan_retention_days = p.plan_retention_days
    form.buffer_margin_working_days = p.buffer_margin_working_days
    form.promise_hysteresis_minutes = p.promise_hysteresis_minutes
    form.default_material_lead_days = p.default_material_lead_days
    form.digest_mail_enabled = p.digest_mail_enabled
    form.digest_time = p.digest_time.slice(0, 5)
  },
  { immediate: true },
)

const { saving, onSave } = useSettingsSave(() => store.savePlanning({ ...form }))

defineExpose({ form })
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
        </template>
      </Toolbar>
    </template>

    <div class="settings-fields">
      <div class="field-row">
        <label :for="`${uid}-commit-horizon`">
          {{ t('adminSettings.planning.commitHorizonWorkingDays') }}
          <small class="hint">{{ t('adminSettings.planning.commitHorizonHint') }}</small>
        </label>
        <InputNumber
          v-model="form.commit_horizon_working_days"
          :input-id="`${uid}-commit-horizon`"
          :disabled="!canWrite"
          :min="1"
          :max="20"
          :use-grouping="false"
        />
      </div>
      <div class="field-row">
        <label :for="`${uid}-plan-retention`">
          {{ t('adminSettings.planning.planRetentionDays') }}
          <small class="hint">{{ t('adminSettings.planning.planRetentionHint') }}</small>
        </label>
        <InputNumber
          v-model="form.plan_retention_days"
          :input-id="`${uid}-plan-retention`"
          :disabled="!canWrite"
          :min="30"
          :max="3650"
          :use-grouping="false"
        />
      </div>
      <div class="field-row">
        <span :id="`${uid}-booking-quality-since`" class="field-caption">
          {{ t('adminSettings.planning.bookingQualitySince') }}
          <small class="hint">{{ t('adminSettings.planning.bookingQualitySinceHint') }}</small>
        </span>
        <span class="field-value" :aria-labelledby="`${uid}-booking-quality-since`">
          {{
            store.settings?.planning
              ? formatISODateTime(store.settings.planning.booking_quality_since)
              : getEmptyPlaceholder()
          }}
        </span>
      </div>
      <div class="field-row">
        <label :for="`${uid}-buffer-margin`">
          {{ t('adminSettings.planning.bufferMarginWorkingDays') }}
          <small class="hint">{{ t('adminSettings.planning.bufferMarginHint') }}</small>
        </label>
        <InputNumber
          v-model="form.buffer_margin_working_days"
          :input-id="`${uid}-buffer-margin`"
          :disabled="!canWrite"
          :min="0"
          :max="20"
          :use-grouping="false"
        />
      </div>
      <div class="field-row">
        <label :for="`${uid}-hysteresis`">
          {{ t('adminSettings.planning.promiseHysteresisMinutes') }}
          <small class="hint">{{ t('adminSettings.planning.promiseHysteresisHint') }}</small>
        </label>
        <InputNumber
          v-model="form.promise_hysteresis_minutes"
          :input-id="`${uid}-hysteresis`"
          :disabled="!canWrite"
          :min="0"
          :max="1440"
          :use-grouping="false"
        />
      </div>
      <div class="field-row">
        <label :for="`${uid}-material-lead`">
          {{ t('adminSettings.planning.defaultMaterialLeadDays') }}
          <small class="hint">{{ t('adminSettings.planning.defaultMaterialLeadHint') }}</small>
        </label>
        <InputNumber
          v-model="form.default_material_lead_days"
          :input-id="`${uid}-material-lead`"
          :disabled="!canWrite"
          :min="0"
          :max="365"
          :use-grouping="false"
        />
      </div>
      <div class="field-row">
        <label :for="`${uid}-digest-time`">
          {{ t('adminSettings.planning.digestTime') }}
          <small class="hint">{{ t('adminSettings.planning.digestTimeHint') }}</small>
        </label>
        <DatePicker
          v-model="digestTime"
          :input-id="`${uid}-digest-time`"
          :disabled="!canWrite"
          time-only
          hour-format="24"
        />
      </div>
      <div class="field-row">
        <label :for="`${uid}-digest-mail`">
          {{ t('adminSettings.planning.digestMailEnabled') }}
          <small class="hint">{{ t('adminSettings.planning.digestMailHint') }}</small>
        </label>
        <ToggleSwitch
          v-model="form.digest_mail_enabled"
          :input-id="`${uid}-digest-mail`"
          :disabled="!canWrite"
        />
      </div>
    </div>
  </AdminSettingsTabShell>
</template>
