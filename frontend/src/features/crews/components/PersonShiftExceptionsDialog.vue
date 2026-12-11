<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useConfirm } from 'openvue/useconfirm'

import { useAppToast } from '@/core/composables/useAppToast'
import {
  addDays,
  formatISODate,
  startOfWeek,
  toDateKey,
  toLocalDayStart,
  todayStart,
} from '@/core/utils/dates'
import { extractApiError } from '@/core/utils/errors'
import EmptyState from '@/shared/components/EmptyState.vue'
import { HelpDrawer } from '@/shared/help'

import {
  deleteShiftException,
  getShiftExceptions,
  saveShiftException,
  saveShiftWeek,
} from '../api/people'

import type {
  PersonResponse,
  PersonShiftExceptionResponse,
  ShiftResponse,
} from '../types/crewTypes'

interface Props {
  person: PersonResponse | null
  shifts: ShiftResponse[]
  /** Whether the viewer may enter and delete this person's shift exceptions. */
  canEdit: boolean
}

const props = defineProps<Props>()

const visible = defineModel<boolean>('visible', { default: false })

const { t } = useI18n()
// Opens the handbook page that explains this dialog.
const explainVisible = ref(false)
const toast = useAppToast()
const confirm = useConfirm()

const range = reactive({ from: todayStart(), to: addDays(todayStart(), 90) })
const exceptions = ref<PersonShiftExceptionResponse[]>([])
const loading = ref(false)

const dayForm = reactive({
  day: null as Date | null,
  shiftId: null as number | null,
  extraMinutes: null as number | null,
})
const weekForm = reactive({ day: null as Date | null, shiftId: null as number | null })
const saving = ref(false)
const savingWeek = ref(false)
const errorMessage = ref<string | null>(null)

const noRights = computed(() =>
  props.canEdit ? undefined : t('crews.people.shiftExceptionDialog.noRights'),
)

// Archived shifts are not offered for a new exception; the list still
// names them through `shiftName`.
const shiftOptions = computed(() => props.shifts.filter((s) => !s.archived))
const shiftsById = computed(() => new Map(props.shifts.map((s) => [s.id, s])))

const canSaveDay = computed(
  () => props.canEdit && !!dayForm.day && (dayForm.shiftId != null || !!dayForm.extraMinutes),
)
const canSaveWeek = computed(() => props.canEdit && !!weekForm.day && weekForm.shiftId != null)

async function load(): Promise<void> {
  if (!props.person) return
  loading.value = true
  try {
    exceptions.value = await getShiftExceptions({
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
    if (!open) return
    errorMessage.value = null
    void load()
  },
  { immediate: true },
)

watch(
  () => [range.from, range.to],
  () => {
    if (visible.value) void load()
  },
)

function shiftName(exception: PersonShiftExceptionResponse): string {
  if (exception.shift_id == null) return t('crews.people.shiftExceptionDialog.defaultShift')
  return shiftsById.value.get(exception.shift_id)?.name ?? `#${exception.shift_id}`
}

function byDate(list: PersonShiftExceptionResponse[]): PersonShiftExceptionResponse[] {
  return [...list].sort((a, b) => a.exception_date.localeCompare(b.exception_date))
}

/** Puts a listed exception into the day form, so saving changes it. */
function onEdit(exception: PersonShiftExceptionResponse): void {
  dayForm.day = toLocalDayStart(exception.exception_date)
  dayForm.shiftId = exception.shift_id
  dayForm.extraMinutes = exception.extra_minutes
}

/** Enters the exception on its day; a second one on the same day replaces it. */
async function onSaveDay(): Promise<void> {
  if (!props.person || !dayForm.day) return
  saving.value = true
  errorMessage.value = null
  try {
    const saved = await saveShiftException(props.person.user_id, {
      exception_date: toDateKey(dayForm.day),
      shift_id: dayForm.shiftId,
      extra_minutes: dayForm.extraMinutes || null,
    })
    exceptions.value = byDate([...exceptions.value.filter((e) => e.id !== saved.id), saved])
    dayForm.day = null
    dayForm.shiftId = null
    dayForm.extraMinutes = null
  } catch (e) {
    errorMessage.value = extractApiError(e) ?? t('crews.people.errors.unknown')
  } finally {
    saving.value = false
  }
}

/** Sets the shift on the days of the week it has hours on. */
async function onSaveWeek(): Promise<void> {
  if (!props.person || !weekForm.day || weekForm.shiftId == null) return
  savingWeek.value = true
  errorMessage.value = null
  try {
    const week = await saveShiftWeek(props.person.user_id, {
      week_date: toDateKey(weekForm.day),
      shift_id: weekForm.shiftId,
    })
    const ids = new Set(week.map((e) => e.id))
    exceptions.value = byDate([...exceptions.value.filter((e) => !ids.has(e.id)), ...week])
    weekForm.day = null
  } catch (e) {
    errorMessage.value = extractApiError(e) ?? t('crews.people.errors.unknown')
  } finally {
    savingWeek.value = false
  }
}

const weekLabel = computed(() =>
  weekForm.day
    ? t('crews.people.shiftExceptionDialog.weekOf', {
        date: formatISODate(toDateKey(startOfWeek(weekForm.day))),
      })
    : t('crews.people.shiftExceptionDialog.hints.week'),
)

async function remove(exception: PersonShiftExceptionResponse): Promise<void> {
  try {
    await deleteShiftException(exception.id)
    exceptions.value = exceptions.value.filter((e) => e.id !== exception.id)
  } catch (e) {
    toast.error(extractApiError(e) ?? t('crews.people.errors.unknown'))
  }
}

function onDelete(exception: PersonShiftExceptionResponse): void {
  confirm.require({
    message: t('crews.people.shiftExceptionDialog.deleteConfirm', {
      date: formatISODate(exception.exception_date),
    }),
    header: t('common.delete'),
    icon: 'mdi mdi-delete-outline',
    rejectProps: { label: t('common.cancel'), severity: 'secondary' },
    acceptProps: { label: t('common.delete'), severity: 'danger' },
    accept: () => void remove(exception),
  })
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    :style="{ width: 'var(--dialog-width-lg)' }"
  >
    <template #header>
      <div class="shift-exceptions-header">
        <span class="p-dialog-title">{{ t('crews.people.shiftExceptionDialog.title', { name: person?.full_name ?? '' }) }}</span>
        <Button
          type="button"
          class="shift-exceptions-explain-button"
          icon="mdi mdi-help"
          :aria-label="t('crews.people.shiftExceptionDialog.explain')"
          severity="secondary"
          rounded
          text
          v-tooltip.bottom="t('crews.people.shiftExceptionDialog.explain')"
          @click="explainVisible = true"
        />
      </div>
    </template>
    <div class="shift-exceptions">
      <div class="range">
        <label for="shift-exception-from">{{ t('crews.people.shiftExceptionDialog.from') }}</label>
        <DatePicker input-id="shift-exception-from" v-model="range.from" size="small" />
        <label for="shift-exception-to">{{ t('crews.people.shiftExceptionDialog.to') }}</label>
        <DatePicker input-id="shift-exception-to" v-model="range.to" size="small" />
      </div>

      <DataTable :value="exceptions" :loading="loading" data-key="id" size="small">
        <Column :header="t('crews.people.shiftExceptionDialog.columns.day')">
          <template #body="{ data }">{{
            formatISODate((data as PersonShiftExceptionResponse).exception_date)
          }}</template>
        </Column>
        <Column :header="t('crews.people.shiftExceptionDialog.columns.shift')">
          <template #body="{ data }">
            <span :class="{ 'text-muted': (data as PersonShiftExceptionResponse).shift_id == null }">{{
              shiftName(data as PersonShiftExceptionResponse)
            }}</span>
          </template>
        </Column>
        <Column :header="t('crews.people.shiftExceptionDialog.columns.extra')">
          <template #body="{ data }">
            <span v-if="(data as PersonShiftExceptionResponse).extra_minutes != null">{{
              t('crews.people.minutes', {
                minutes: (data as PersonShiftExceptionResponse).extra_minutes,
              })
            }}</span>
          </template>
        </Column>
        <Column
          field="entered_by_full_name"
          :header="t('crews.people.shiftExceptionDialog.columns.enteredBy')"
        />
        <Column class="column-fit">
          <template #body="{ data }">
            <div class="row-actions" v-tooltip.top="noRights">
              <Button
                icon="mdi mdi-pencil"
                size="small"
                severity="secondary"
                text
                :disabled="!canEdit"
                v-tooltip.top.focus="t('crews.people.shiftExceptionDialog.edit')"
                :aria-label="t('crews.people.shiftExceptionDialog.edit')"
                @click="onEdit(data as PersonShiftExceptionResponse)"
              />
              <Button
                icon="mdi mdi-delete-outline"
                size="small"
                severity="danger"
                text
                :disabled="!canEdit"
                v-tooltip.top.focus="t('common.delete')"
                :aria-label="t('common.delete')"
                @click="onDelete(data as PersonShiftExceptionResponse)"
              />
            </div>
          </template>
        </Column>
        <template #empty>
          <EmptyState :message="t('crews.people.shiftExceptionDialog.empty')" />
        </template>
      </DataTable>

      <fieldset class="dialog-section">
        <legend>{{ t('crews.people.shiftExceptionDialog.dayLegend') }}</legend>
        <form class="day-form" @submit.prevent="onSaveDay">
          <DatePicker
            v-model="dayForm.day"
            show-button-bar
            size="small"
            :disabled="!canEdit"
            :placeholder="t('crews.people.shiftExceptionDialog.day')"
            :aria-label="t('crews.people.shiftExceptionDialog.day')"
          />
          <Select
            v-model="dayForm.shiftId"
            :options="shiftOptions"
            option-label="name"
            option-value="id"
            show-clear
            size="small"
            :disabled="!canEdit"
            :placeholder="t('crews.people.shiftExceptionDialog.defaultShift')"
            :aria-label="t('crews.people.shiftExceptionDialog.shift')"
          />
          <InputNumber
            v-model="dayForm.extraMinutes"
            :min="1"
            :max="1440"
            :use-grouping="false"
            size="small"
            :disabled="!canEdit"
            :aria-label="t('crews.people.shiftExceptionDialog.extraMinutes')"
            :placeholder="t('crews.people.shiftExceptionDialog.extraMinutes')"
          />
          <span v-tooltip.top="noRights">
            <Button
              type="submit"
              :label="t('crews.people.shiftExceptionDialog.saveDay')"
              icon="mdi mdi-content-save-outline"
              size="small"
              :loading="saving"
              :disabled="!canSaveDay"
            />
          </span>
        </form>
        <small class="hint">{{ t('crews.people.shiftExceptionDialog.hints.day') }}</small>
      </fieldset>

      <fieldset class="dialog-section">
        <legend>{{ t('crews.people.shiftExceptionDialog.weekLegend') }}</legend>
        <form class="week-form" @submit.prevent="onSaveWeek">
          <DatePicker
            v-model="weekForm.day"
            show-week
            size="small"
            :disabled="!canEdit"
            :placeholder="t('crews.people.shiftExceptionDialog.weekDay')"
            :aria-label="t('crews.people.shiftExceptionDialog.weekDay')"
          />
          <Select
            v-model="weekForm.shiftId"
            :options="shiftOptions"
            option-label="name"
            option-value="id"
            size="small"
            :disabled="!canEdit"
            :placeholder="t('crews.people.shiftExceptionDialog.shift')"
            :aria-label="t('crews.people.shiftExceptionDialog.weekShift')"
          />
          <span v-tooltip.top="noRights">
            <Button
              type="submit"
              :label="t('crews.people.shiftExceptionDialog.saveWeek')"
              icon="mdi mdi-calendar-week"
              size="small"
              :loading="savingWeek"
              :disabled="!canSaveWeek"
            />
          </span>
        </form>
        <small class="hint">{{ weekLabel }}</small>
      </fieldset>

      <Message v-if="errorMessage" severity="error">{{ errorMessage }}</Message>
    </div>
  </Dialog>
  <HelpDrawer v-model:visible="explainVisible" slug="resources/crew-people" anchor="shift-exceptions" />
</template>

<style scoped lang="scss">
.shift-exceptions-header {
  display: flex;
  flex: 1 1 auto;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-4);
  min-width: 0;
}

.shift-exceptions-explain-button :deep(.mdi) {
  font-size: var(--font-size-sm);
}

.shift-exceptions {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
}

.range,
.day-form,
.week-form {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
}

.hint {
  color: var(--p-text-muted-color);
}
</style>
