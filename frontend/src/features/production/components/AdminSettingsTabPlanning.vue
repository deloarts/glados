<script setup lang="ts">
import { computed, reactive, useId, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { AdminSettingsTabShell, useAdminSettingsStore, useSettingsSave } from '@/features/admin-settings'
import { usePermissions } from '@/core/composables/usePermissions'
import { Permission } from '@/core/auth/permissions'
import { formatISODateTime } from '@/core/utils/dates'
import { getEmptyPlaceholder } from '@/core/utils/emptyValue'
import { HelpButton } from '@/shared/help'

// The planning features that work next to the scheduler: how far ahead the
// nightly baseline records, how long recorded plans are kept, from when the
// booking quality view counts bookings, and how the lot promise measures its
// buffer and reports it in the morning digest, how learned estimates weigh
// their samples, whether the constructive engine runs beside the walk, and
// whether it draws people's minutes once it dates the orders, and how lots
// are released to the floor.
// The booking quality start is set once and only shown.
const { t } = useI18n()
// Prefixes the ids that tie each label to its control.
const uid = useId()
const store = useAdminSettingsStore()
const { hasPermission } = usePermissions()

const canWrite = hasPermission(Permission.WRITE_SETTINGS)
// The reason every disabled control names when the permission is missing.
const writeBlocked = computed(() => (canWrite ? undefined : t('adminSettings.planning.writeBlocked')))

interface Form {
  commit_horizon_working_days: number
  commit_stale_working_days: number
  dispatch_tolerance: number
  release_mode: ReleaseMode
  plan_retention_days: number
  buffer_margin_working_days: number
  promise_hysteresis_minutes: number
  default_material_lead_days: number
  digest_mail_enabled: boolean
  // HH:MM in the tenant's time, as the backend stores it.
  digest_time: string
  learning_mode: LearningMode
  learning_anchor_weight: number
  learning_half_life_days: number
  learning_revision_threshold: number
  learning_min_samples: number
  engine_time_budget_seconds: number
  plan_with_people: boolean
}

type LearningMode = 'off' | 'show_only'
type ReleaseMode = 'manual' | 'automatic' | 'off'

const form = reactive<Form>({
  commit_horizon_working_days: 5,
  commit_stale_working_days: 2,
  dispatch_tolerance: 3,
  release_mode: 'automatic',
  plan_retention_days: 400,
  buffer_margin_working_days: 2,
  promise_hysteresis_minutes: 120,
  default_material_lead_days: 10,
  digest_mail_enabled: false,
  digest_time: '06:00',
  learning_mode: 'show_only',
  learning_anchor_weight: 2,
  learning_half_life_days: 182,
  learning_revision_threshold: 25,
  learning_min_samples: 3,
  engine_time_budget_seconds: 10,
  plan_with_people: true,
})

const releaseModeOptions = computed<{ label: string; value: ReleaseMode }[]>(() => [
  { label: t('adminSettings.planning.releaseModeAutomatic'), value: 'automatic' },
  { label: t('adminSettings.planning.releaseModeManual'), value: 'manual' },
  { label: t('adminSettings.planning.releaseModeOff'), value: 'off' },
])

const learningModeOptions = computed<{ label: string; value: LearningMode }[]>(() => [
  { label: t('adminSettings.planning.learningModeOff'), value: 'off' },
  { label: t('adminSettings.planning.learningModeShowOnly'), value: 'show_only' },
])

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
    form.commit_stale_working_days = p.commit_stale_working_days
    form.dispatch_tolerance = p.dispatch_tolerance
    form.release_mode = p.release_mode
    form.plan_retention_days = p.plan_retention_days
    form.buffer_margin_working_days = p.buffer_margin_working_days
    form.promise_hysteresis_minutes = p.promise_hysteresis_minutes
    form.default_material_lead_days = p.default_material_lead_days
    form.digest_mail_enabled = p.digest_mail_enabled
    form.digest_time = p.digest_time.slice(0, 5)
    form.learning_mode = p.learning_mode
    form.learning_anchor_weight = p.learning_anchor_weight
    form.learning_half_life_days = p.learning_half_life_days
    form.learning_revision_threshold = p.learning_revision_threshold
    form.learning_min_samples = p.learning_min_samples
    form.engine_time_budget_seconds = p.engine_time_budget_seconds
    form.plan_with_people = p.plan_with_people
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
          <span v-tooltip.bottom="writeBlocked">
            <Button
              :label="t('common.save')"
              icon="mdi mdi-content-save"
              text
              severity="contrast"
              :loading="saving"
              :disabled="!canWrite"
              @click="onSave"
            />
          </span>
        </template>
        <template #end>
          <HelpButton slug="production/planning-settings" rounded />
        </template>
      </Toolbar>
    </template>

    <div class="settings-fields">
      <div v-tooltip.top="writeBlocked" class="field-row">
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
      <div v-tooltip.top="writeBlocked" class="field-row">
        <label :for="`${uid}-commit-stale`">
          {{ t('adminSettings.planning.commitStaleWorkingDays') }}
          <small class="hint">{{ t('adminSettings.planning.commitStaleHint') }}</small>
        </label>
        <InputNumber
          v-model="form.commit_stale_working_days"
          :input-id="`${uid}-commit-stale`"
          :disabled="!canWrite"
          :min="1"
          :max="20"
          :use-grouping="false"
        />
      </div>
      <div v-tooltip.top="writeBlocked" class="field-row">
        <label :for="`${uid}-dispatch-tolerance`">
          {{ t('adminSettings.planning.dispatchTolerance') }}
          <small class="hint">{{ t('adminSettings.planning.dispatchToleranceHint') }}</small>
        </label>
        <InputNumber
          v-model="form.dispatch_tolerance"
          :input-id="`${uid}-dispatch-tolerance`"
          :disabled="!canWrite"
          :min="1"
          :max="20"
          :use-grouping="false"
        />
      </div>
      <div v-tooltip.top="writeBlocked" class="field-row">
        <label :id="`${uid}-release-mode-label`" :for="`${uid}-release-mode`">
          {{ t('adminSettings.planning.releaseMode') }}
          <small class="hint">{{ t('adminSettings.planning.releaseModeHint') }}</small>
        </label>
        <Select
          v-model="form.release_mode"
          :input-id="`${uid}-release-mode`"
          :aria-labelledby="`${uid}-release-mode-label`"
          :options="releaseModeOptions"
          option-label="label"
          option-value="value"
          :disabled="!canWrite"
        />
      </div>
      <div v-tooltip.top="writeBlocked" class="field-row">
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
      <div v-tooltip.top="writeBlocked" class="field-row">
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
      <div v-tooltip.top="writeBlocked" class="field-row">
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
      <div v-tooltip.top="writeBlocked" class="field-row">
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
      <div v-tooltip.top="writeBlocked" class="field-row">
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
      <div v-tooltip.top="writeBlocked" class="field-row">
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
      <div v-tooltip.top="writeBlocked" class="field-row">
        <label :id="`${uid}-learning-mode-label`" :for="`${uid}-learning-mode`">
          {{ t('adminSettings.planning.learningMode') }}
          <small class="hint">{{ t('adminSettings.planning.learningModeHint') }}</small>
        </label>
        <Select
          v-model="form.learning_mode"
          :input-id="`${uid}-learning-mode`"
          :aria-labelledby="`${uid}-learning-mode-label`"
          :options="learningModeOptions"
          option-label="label"
          option-value="value"
          :disabled="!canWrite"
        />
      </div>
      <div v-tooltip.top="writeBlocked" class="field-row">
        <label :for="`${uid}-learning-anchor-weight`">
          {{ t('adminSettings.planning.learningAnchorWeight') }}
          <small class="hint">{{ t('adminSettings.planning.learningAnchorWeightHint') }}</small>
        </label>
        <InputNumber
          v-model="form.learning_anchor_weight"
          :input-id="`${uid}-learning-anchor-weight`"
          :disabled="!canWrite"
          :min="0"
          :max="50"
          :use-grouping="false"
        />
      </div>
      <div v-tooltip.top="writeBlocked" class="field-row">
        <label :for="`${uid}-learning-half-life`">
          {{ t('adminSettings.planning.learningHalfLifeDays') }}
          <small class="hint">{{ t('adminSettings.planning.learningHalfLifeHint') }}</small>
        </label>
        <InputNumber
          v-model="form.learning_half_life_days"
          :input-id="`${uid}-learning-half-life`"
          :disabled="!canWrite"
          :min="7"
          :max="3650"
          :use-grouping="false"
        />
      </div>
      <div v-tooltip.top="writeBlocked" class="field-row">
        <label :for="`${uid}-learning-revision`">
          {{ t('adminSettings.planning.learningRevisionThreshold') }}
          <small class="hint">{{ t('adminSettings.planning.learningRevisionThresholdHint') }}</small>
        </label>
        <InputNumber
          v-model="form.learning_revision_threshold"
          :input-id="`${uid}-learning-revision`"
          :disabled="!canWrite"
          :min="0"
          :max="100"
          suffix=" %"
          :use-grouping="false"
        />
      </div>
      <div v-tooltip.top="writeBlocked" class="field-row">
        <label :for="`${uid}-learning-min-samples`">
          {{ t('adminSettings.planning.learningMinSamples') }}
          <small class="hint">{{ t('adminSettings.planning.learningMinSamplesHint') }}</small>
        </label>
        <InputNumber
          v-model="form.learning_min_samples"
          :input-id="`${uid}-learning-min-samples`"
          :disabled="!canWrite"
          :min="1"
          :max="100"
          :use-grouping="false"
        />
      </div>
      <div v-tooltip.top="writeBlocked" class="field-row">
        <label :for="`${uid}-engine-time-budget`">
          {{ t('adminSettings.planning.engineTimeBudgetSeconds') }}
          <small class="hint">{{ t('adminSettings.planning.engineTimeBudgetHint') }}</small>
        </label>
        <InputNumber
          v-model="form.engine_time_budget_seconds"
          :input-id="`${uid}-engine-time-budget`"
          :disabled="!canWrite"
          :min="1"
          :max="120"
          suffix=" s"
          :use-grouping="false"
        />
      </div>
      <div v-tooltip.top="writeBlocked" class="field-row">
        <label :for="`${uid}-plan-with-people`">
          {{ t('adminSettings.planning.planWithPeople') }}
          <small class="hint">{{ t('adminSettings.planning.planWithPeopleHint') }}</small>
        </label>
        <ToggleSwitch
          v-model="form.plan_with_people"
          :input-id="`${uid}-plan-with-people`"
          :disabled="!canWrite"
        />
      </div>
    </div>
  </AdminSettingsTabShell>
</template>
