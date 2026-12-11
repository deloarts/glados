<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useConfirm } from 'openvue/useconfirm'

import { useAppToast } from '@/core/composables/useAppToast'
import { addDays, formatISODate, toDateKey, todayStart } from '@/core/utils/dates'
import { extractApiError } from '@/core/utils/errors'
import EmptyState from '@/shared/components/EmptyState.vue'
import { HelpDrawer } from '@/shared/help'

import { deleteAbsence, getAbsences, saveAbsence } from '../api/people'

import type { PersonAbsenceResponse, PersonResponse } from '../types/crewTypes'

interface Props {
  person: PersonResponse | null
  /** Whether the viewer may enter and delete this person's absences. */
  canEdit: boolean
}

const props = defineProps<Props>()

const visible = defineModel<boolean>('visible', { default: false })

const { t } = useI18n()
// Opens the handbook page that explains this dialog.
const explainVisible = ref(false)
const toast = useAppToast()
// Why the controls are disabled, shown as their tooltip.
const noRights = computed(() => (props.canEdit ? undefined : t('crews.people.absenceDialog.noRights')))
const confirm = useConfirm()

const range = reactive({ from: todayStart(), to: addDays(todayStart(), 90) })
const absences = ref<PersonAbsenceResponse[]>([])
const loading = ref(false)

const form = reactive({ day: null as Date | null, wholeDay: true, minutes: 120 as number | null })
const saving = ref(false)
const errorMessage = ref<string | null>(null)

async function load(): Promise<void> {
  if (!props.person) return
  loading.value = true
  try {
    absences.value = await getAbsences({
      date_from: toDateKey(range.from),
      date_to: toDateKey(range.to),
      user_id: props.person.user_id,
    })
  } catch (e) {
    toast.error(extractApiError(e) ?? t('crews.people.errors.unknown'))
  } finally {
    loading.value = false
  }
}

watch(
  () => [visible.value, props.person?.user_id] as const,
  ([open]) => {
    if (open) void load()
  },
  { immediate: true },
)

watch(
  () => [range.from, range.to],
  () => {
    if (visible.value) void load()
  },
)

function extent(absence: PersonAbsenceResponse): string {
  return absence.minutes == null
    ? t('crews.people.absenceDialog.extentWholeDay')
    : t('crews.people.minutes', { minutes: absence.minutes })
}

/** Enters the absence on its day; a second one on the same day replaces it. */
async function onAdd(): Promise<void> {
  if (!props.person || !form.day) return
  saving.value = true
  errorMessage.value = null
  try {
    const saved = await saveAbsence(props.person.user_id, {
      absence_date: toDateKey(form.day),
      minutes: form.wholeDay ? null : form.minutes,
    })
    absences.value = [...absences.value.filter((a) => a.id !== saved.id), saved].sort((a, b) =>
      a.absence_date.localeCompare(b.absence_date),
    )
    form.day = null
  } catch (e) {
    errorMessage.value = extractApiError(e) ?? t('crews.people.errors.unknown')
  } finally {
    saving.value = false
  }
}

async function remove(absence: PersonAbsenceResponse): Promise<void> {
  try {
    await deleteAbsence(absence.id)
    absences.value = absences.value.filter((a) => a.id !== absence.id)
  } catch (e) {
    toast.error(extractApiError(e) ?? t('crews.people.errors.unknown'))
  }
}

function onDelete(absence: PersonAbsenceResponse): void {
  confirm.require({
    message: t('crews.people.absenceDialog.deleteConfirm', {
      date: formatISODate(absence.absence_date),
    }),
    header: t('common.delete'),
    icon: 'mdi mdi-delete-outline',
    rejectProps: { label: t('common.cancel'), severity: 'secondary' },
    acceptProps: { label: t('common.delete'), severity: 'danger' },
    accept: () => void remove(absence),
  })
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    :style="{ width: 'var(--dialog-width-md)' }"
  >
    <template #header>
      <div class="absences-header">
        <span class="p-dialog-title">{{ t('crews.people.absenceDialog.title', { name: person?.full_name ?? '' }) }}</span>
        <Button
          type="button"
          class="absences-explain-button"
          icon="mdi mdi-help"
          :aria-label="t('crews.people.absenceDialog.explain')"
          severity="secondary"
          rounded
          text
          v-tooltip.bottom="t('crews.people.absenceDialog.explain')"
          @click="explainVisible = true"
        />
      </div>
    </template>
    <div class="absences">
      <div class="range">
        <label for="absence-from">{{ t('crews.people.absenceDialog.from') }}</label>
        <DatePicker input-id="absence-from" v-model="range.from" size="small" />
        <label for="absence-to">{{ t('crews.people.absenceDialog.to') }}</label>
        <DatePicker input-id="absence-to" v-model="range.to" size="small" />
      </div>

      <DataTable :value="absences" :loading="loading" data-key="id" size="small">
        <Column :header="t('crews.people.absenceDialog.columns.day')">
          <template #body="{ data }">{{
            formatISODate((data as PersonAbsenceResponse).absence_date)
          }}</template>
        </Column>
        <Column :header="t('crews.people.absenceDialog.columns.extent')">
          <template #body="{ data }">{{ extent(data as PersonAbsenceResponse) }}</template>
        </Column>
        <Column
          field="entered_by_full_name"
          :header="t('crews.people.absenceDialog.columns.enteredBy')"
        />
        <Column class="column-fit">
          <template #body="{ data }">
            <span v-tooltip.top="noRights">
              <Button
                icon="mdi mdi-delete-outline"
                size="small"
                severity="danger"
                text
                :disabled="!canEdit"
                v-tooltip.top.focus="t('common.delete')"
                :aria-label="t('common.delete')"
                @click="onDelete(data as PersonAbsenceResponse)"
              />
            </span>
          </template>
        </Column>
        <template #empty>
          <EmptyState :message="t('crews.people.absenceDialog.empty')" />
        </template>
      </DataTable>

      <form v-tooltip.top="noRights" class="add-form" @submit.prevent="onAdd">
        <DatePicker
          v-model="form.day"
          show-button-bar
          size="small"
          :disabled="!canEdit"
          :placeholder="t('crews.people.absenceDialog.day')"
          :aria-label="t('crews.people.absenceDialog.day')"
        />
        <label class="whole-day">
          <Checkbox v-model="form.wholeDay" binary :disabled="!canEdit" />
          {{ t('crews.people.absenceDialog.wholeDay') }}
        </label>
        <InputNumber
          v-if="!form.wholeDay"
          v-model="form.minutes"
          :min="1"
          :max="1440"
          :use-grouping="false"
          size="small"
          :disabled="!canEdit"
          :aria-label="t('crews.people.absenceDialog.minutes')"
          :placeholder="t('crews.people.absenceDialog.minutes')"
        />
        <Button
          type="submit"
          :label="t('crews.people.absenceDialog.add')"
          icon="mdi mdi-plus"
          size="small"
          :loading="saving"
          :disabled="!canEdit || !form.day"
        />
      </form>
      <Message v-if="errorMessage" severity="error">{{ errorMessage }}</Message>
    </div>
  </Dialog>
  <HelpDrawer v-model:visible="explainVisible" slug="resources/crew-people" anchor="absences" />
</template>

<style scoped lang="scss">
.absences-header {
  display: flex;
  flex: 1 1 auto;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-4);
  min-width: 0;
}

.absences-explain-button :deep(.mdi) {
  font-size: var(--font-size-sm);
}

.absences {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
}

.range,
.add-form {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
}

.whole-day {
  display: inline-flex;
  align-items: center;
  gap: var(--space-1);
}
</style>
