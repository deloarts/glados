<script setup lang="ts">
import { useI18n } from 'vue-i18n'

import WeeklyHoursGrid from '@/shared/components/WeeklyHoursGrid.vue'
import { useEntityFormDialog } from '@/shared/composables/useEntityFormDialog'
import { copyWeeklyHours, defaultWeeklyHours, type WeeklyHours } from '@/shared/utils/weeklyHours'

import { useShiftsStore } from '../stores/shiftsStore'

import type { ShiftResponse } from '../types/crewTypes'

interface Props {
  shift?: ShiftResponse | null
}

const props = defineProps<Props>()

const emit = defineEmits<{
  saved: [shift: ShiftResponse]
}>()

const visible = defineModel<boolean>('visible', { default: false })

const { t } = useI18n()
const store = useShiftsStore()

interface FormState {
  name: string
  note: string
  weekly_hours: WeeklyHours
}

const { form, submitting, errorMessage, isEditMode, onSubmit, onCancel } = useEntityFormDialog<
  ShiftResponse,
  FormState
>({
  visible,
  entity: () => props.shift,
  emptyForm: () => ({ name: '', note: '', weekly_hours: defaultWeeklyHours() }),
  formFromEntity: (shift) => ({
    name: shift.name,
    note: shift.note ?? '',
    weekly_hours: copyWeeklyHours(shift.weekly_hours),
  }),
  validate: (form) => (form.name.trim() ? null : t('crews.shifts.form.errors.required')),
  save: (form, isEditMode, shift) => {
    const payload = {
      name: form.name.trim(),
      note: form.note.trim() || null,
      weekly_hours: copyWeeklyHours(form.weekly_hours),
    }
    return isEditMode && shift ? store.update(shift.id, payload) : store.create(payload)
  },
  onSaved: (saved) => emit('saved', saved),
  unknownErrorMessage: t('crews.shifts.form.errors.unknown'),
})
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    :header="isEditMode ? t('crews.shifts.form.editTitle') : t('crews.shifts.form.createTitle')"
    :style="{ width: 'var(--dialog-width-md)' }"
  >
    <form class="shift-form" @submit.prevent="onSubmit">
      <div class="field">
        <label for="shift-name">{{ t('crews.shifts.form.fields.name') }} *</label>
        <InputText id="shift-name" v-model="form.name" fluid autocomplete="off" />
      </div>
      <div class="field">
        <span class="field-label">{{ t('crews.shifts.form.fields.hours') }}</span>
        <WeeklyHoursGrid v-model:hours="form.weekly_hours" />
      </div>
      <div class="field">
        <label for="shift-note">{{ t('crews.shifts.form.fields.note') }}</label>
        <Textarea id="shift-note" v-model="form.note" rows="2" fluid auto-resize />
      </div>

      <Message v-if="errorMessage" severity="error" class="mt-2">{{ errorMessage }}</Message>

      <div class="form-footer">
        <Button
          type="button"
          :label="t('common.cancel')"
          severity="secondary"
          @click="onCancel"
          :disabled="submitting"
        />
        <Button type="submit" :label="t('common.save')" :loading="submitting" />
      </div>
    </form>
  </Dialog>
</template>

<style scoped lang="scss">
.shift-form {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.field {
  display: flex;
  flex-direction: column;
  gap: var(--space-1);

  label,
  .field-label {
    font-size: var(--font-size-sm);
    font-weight: 500;
  }
}
</style>
