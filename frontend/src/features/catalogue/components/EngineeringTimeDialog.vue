<script setup lang="ts">
// The engineering time of one made item revision: every entry with the
// person, the day and the hours, and a form that adds one or corrects it.
// The cost column needs read:costs, and the backend withholds the amounts
// without it.
import { computed, reactive, ref, useId, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useConfirm } from 'openvue/useconfirm'

import { getUserDirectory } from '@/core/api/users/getUserDirectory'
import { Permission } from '@/core/auth/permissions'
import { useAppToast } from '@/core/composables/useAppToast'
import { useCostAccess } from '@/core/composables/useCostAccess'
import { API_MAX_PAGE_SIZE } from '@/core/constants/table'
import { useCurrentUserStore } from '@/core/stores/currentUserStore'
import { formatPrice } from '@/core/utils/currency'
import { formatISODate, toDateKey, todayStart, toLocalDayStart } from '@/core/utils/dates'
import { getEmptyPlaceholder } from '@/core/utils/emptyValue'
import { extractApiError } from '@/core/utils/errors'
import EmptyState from '@/shared/components/EmptyState.vue'
import { useMissingPermission } from '@/shared/composables/useMissingPermission'
import { useSubmitAction } from '@/shared/composables/useSubmitAction'
import { HelpDrawer } from '@/shared/help'
import { formatHours } from '@/shared/utils/formatHours'

import {
  createEngineeringTime,
  deleteEngineeringTime,
  getEngineeringTimes,
  updateEngineeringTime,
} from '../api/engineeringTimes'

import type { UserSummary } from '@/core/types/userResponse'
import type { EngineeringTimeResponse } from '../types/engineeringTime'

const props = defineProps<{ itemId: number; itemLabel: string }>()
const emit = defineEmits<{ changed: [] }>()
const visible = defineModel<boolean>('visible', { default: false })

const { t } = useI18n()
const uid = useId()
const toast = useAppToast()
const confirm = useConfirm()
const currentUser = useCurrentUserStore()
const { canReadCosts } = useCostAccess()
const { missing } = useMissingPermission()
const blockedReason = computed(() => missing(Permission.WRITE_MADE_ITEMS))
const explainVisible = ref(false)

const entries = ref<EngineeringTimeResponse[]>([])
const people = ref<UserSummary[]>([])
const loading = ref(false)
const totalMinutes = computed(() => entries.value.reduce((sum, e) => sum + e.minutes, 0))

// Counts the loads, so a slow answer for an earlier item is dropped.
let loadCount = 0

async function load(): Promise<void> {
  const count = ++loadCount
  loading.value = true
  try {
    const found = await getEngineeringTimes(props.itemId)
    if (count === loadCount) entries.value = found
  } catch (e) {
    if (count !== loadCount) return
    toast.error(extractApiError(e) ?? t('catalogue.itemDetail.sectionError'))
  } finally {
    if (count === loadCount) loading.value = false
  }
}

// Only people with an account of their own spend time. An entry keeps its
// person once they left, so that one is offered as well.
async function loadPeople(): Promise<void> {
  try {
    const directory = await getUserDirectory({
      limit: API_MAX_PAGE_SIZE,
      is_active: true,
      is_service_account: false,
    })
    people.value = directory.items.filter((u) => !u.is_shared_account && !u.is_systemuser)
  } catch (e) {
    toast.error(extractApiError(e) ?? t('catalogue.itemDetail.sectionError'))
  }
}

const editing = ref<EngineeringTimeResponse | null>(null)
const personOptions = computed(() => {
  const options = people.value.map((u) => ({ id: u.id, name: u.full_name }))
  const kept = editing.value
  if (kept && !options.some((o) => o.id === kept.person_id)) {
    options.push({ id: kept.person_id, name: kept.person_full_name })
  }
  return options
})

const form = reactive<{
  personId: number | null
  workedOn: Date | null
  hours: number | null
  note: string
}>({ personId: null, workedOn: null, hours: null, note: '' })

const { submitting, errorMessage, run } = useSubmitAction()

function resetForm(): void {
  editing.value = null
  errorMessage.value = null
  Object.assign(form, {
    personId: currentUser.user?.id ?? null,
    workedOn: todayStart(),
    hours: null,
    note: '',
  })
}

watch([visible, () => props.itemId], ([isVisible]) => {
  if (!isVisible) return
  entries.value = []
  resetForm()
  void load()
  if (!blockedReason.value) void loadPeople()
})

function onEdit(entry: EngineeringTimeResponse): void {
  errorMessage.value = null
  editing.value = entry
  Object.assign(form, {
    personId: entry.person_id,
    workedOn: toLocalDayStart(entry.worked_on),
    hours: entry.minutes / 60,
    note: entry.note ?? '',
  })
}

async function onSubmit(): Promise<void> {
  const { personId, workedOn } = form
  const minutes = Math.round((form.hours ?? 0) * 60)
  if (!personId || !workedOn || minutes < 1) {
    errorMessage.value = t('catalogue.itemDetail.engineering.required')
    return
  }
  await run(async () => {
    const payload = {
      person_id: personId,
      worked_on: toDateKey(workedOn),
      minutes,
      note: form.note.trim() || null,
    }
    if (editing.value) await updateEngineeringTime(editing.value.id, payload)
    else await createEngineeringTime({ ...payload, made_item_id: props.itemId })
    resetForm()
    emit('changed')
    await load()
  }, t('catalogue.itemDetail.engineering.saveFailed'))
}

function onDelete(entry: EngineeringTimeResponse): void {
  async function onAccept(): Promise<void> {
    try {
      await deleteEngineeringTime(entry.id)
      if (editing.value?.id === entry.id) resetForm()
      emit('changed')
    } catch (e) {
      toast.error(extractApiError(e) ?? t('catalogue.itemDetail.engineering.deleteFailed'))
    }
    await load()
  }

  confirm.require({
    message: t('catalogue.itemDetail.engineering.deleteConfirm', {
      hours: formatHours(entry.minutes),
      name: entry.person_full_name,
      date: formatISODate(entry.worked_on),
    }),
    header: t('common.delete'),
    icon: 'mdi mdi-delete-outline',
    rejectProps: { label: t('common.cancel'), severity: 'secondary' },
    acceptProps: { label: t('common.delete'), severity: 'danger' },
    accept: () => void onAccept(),
  })
}
</script>

<template>
  <Dialog v-model:visible="visible" modal :style="{ width: 'var(--dialog-width-lg)' }">
    <template #header>
      <div class="engineering-header">
        <span class="p-dialog-title">{{
          t('catalogue.itemDetail.engineering.title', { item: itemLabel })
        }}</span>
        <Button
          type="button"
          icon="mdi mdi-help"
          :aria-label="t('catalogue.itemDetail.engineering.explain')"
          severity="secondary"
          rounded
          text
          v-tooltip.bottom="t('catalogue.itemDetail.engineering.explain')"
          @click="explainVisible = true"
        />
      </div>
    </template>

    <div class="engineering">
      <p class="total" data-testid="engineering-total">
        {{ t('catalogue.itemDetail.engineering.total', { hours: formatHours(totalMinutes) }) }}
      </p>

      <DataTable :value="entries" size="small" data-key="id" :loading="loading">
        <Column :header="t('catalogue.itemDetail.engineering.day')">
          <template #body="{ data }">{{
            formatISODate((data as EngineeringTimeResponse).worked_on)
          }}</template>
        </Column>
        <Column :header="t('catalogue.itemDetail.engineering.person')">
          <template #body="{ data }">{{ (data as EngineeringTimeResponse).person_full_name }}</template>
        </Column>
        <Column :header="t('catalogue.itemDetail.engineering.hours')">
          <template #body="{ data }">{{
            formatHours((data as EngineeringTimeResponse).minutes)
          }}</template>
        </Column>
        <Column v-if="canReadCosts" :header="t('catalogue.itemDetail.engineering.cost')">
          <template #body="{ data }">
            <span
              v-tooltip.top="
                (data as EngineeringTimeResponse).amount === null
                  ? t('catalogue.itemDetail.engineering.noRate')
                  : undefined
              "
              >{{ formatPrice((data as EngineeringTimeResponse).amount) }}</span
            >
          </template>
        </Column>
        <Column :header="t('catalogue.itemDetail.engineering.note')">
          <template #body="{ data }">{{
            (data as EngineeringTimeResponse).note ?? getEmptyPlaceholder()
          }}</template>
        </Column>
        <Column style="width: 6rem">
          <template #body="{ data }">
            <div class="row-actions">
              <span v-tooltip.top="blockedReason || undefined">
                <Button
                  icon="mdi mdi-pencil"
                  size="small"
                  severity="secondary"
                  text
                  :disabled="!!blockedReason"
                  v-tooltip.top.focus="t('catalogue.itemDetail.engineering.correct')"
                  :aria-label="t('catalogue.itemDetail.engineering.correct')"
                  @click="onEdit(data as EngineeringTimeResponse)"
                />
              </span>
              <span v-tooltip.top="blockedReason || undefined">
                <Button
                  icon="mdi mdi-delete-outline"
                  size="small"
                  severity="danger"
                  text
                  :disabled="!!blockedReason"
                  v-tooltip.top.focus="t('common.delete')"
                  :aria-label="t('common.delete')"
                  @click="onDelete(data as EngineeringTimeResponse)"
                />
              </span>
            </div>
          </template>
        </Column>
        <template #empty>
          <EmptyState :message="t('catalogue.itemDetail.engineering.empty')" />
        </template>
      </DataTable>

      <form class="entry-form" @submit.prevent="onSubmit">
        <h3>
          {{
            editing
              ? t('catalogue.itemDetail.engineering.correct')
              : t('catalogue.itemDetail.engineering.add')
          }}
        </h3>
        <div class="form-fields">
          <div class="field">
            <label :id="`${uid}-person-label`" :for="`${uid}-person`"
              >{{ t('catalogue.itemDetail.engineering.person') }} *</label
            >
            <Select
              v-model="form.personId"
              :input-id="`${uid}-person`"
              :aria-labelledby="`${uid}-person-label`"
              :options="personOptions"
              option-label="name"
              option-value="id"
              filter
              :disabled="!!blockedReason"
              fluid
            />
          </div>
          <div class="field">
            <label :for="`${uid}-day`">{{ t('catalogue.itemDetail.engineering.day') }} *</label>
            <DatePicker
              v-model="form.workedOn"
              :input-id="`${uid}-day`"
              :max-date="todayStart()"
              :disabled="!!blockedReason"
              show-icon
              fluid
            />
          </div>
          <div class="field">
            <label :for="`${uid}-hours`">{{ t('catalogue.itemDetail.engineering.hours') }} *</label>
            <InputNumber
              v-model="form.hours"
              :input-id="`${uid}-hours`"
              :min="0"
              :max="24"
              :step="0.25"
              :max-fraction-digits="2"
              show-buttons
              :disabled="!!blockedReason"
              fluid
            />
          </div>
          <div class="field">
            <label :for="`${uid}-note`">{{ t('catalogue.itemDetail.engineering.note') }}</label>
            <InputText :id="`${uid}-note`" v-model="form.note" :disabled="!!blockedReason" fluid />
          </div>
        </div>
        <Message v-if="errorMessage" severity="error" data-testid="engineering-error">{{
          errorMessage
        }}</Message>
        <div class="form-footer">
          <Button
            v-if="editing"
            type="button"
            :label="t('common.cancel')"
            severity="secondary"
            :disabled="submitting"
            @click="resetForm"
          />
          <span v-tooltip.top="blockedReason || undefined">
            <Button
              type="submit"
              :label="t('common.save')"
              icon="mdi mdi-content-save"
              :loading="submitting"
              :disabled="!!blockedReason"
              data-testid="engineering-save"
            />
          </span>
        </div>
      </form>
    </div>

    <template #footer>
      <Button :label="t('common.close')" severity="secondary" @click="visible = false" />
    </template>
  </Dialog>
  <HelpDrawer v-model:visible="explainVisible" slug="catalogue/made-items" anchor="real-cost" />
</template>

<style scoped lang="scss">
.engineering-header {
  display: flex;
  flex: 1 1 auto;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-4);
  min-width: 0;
}

.engineering,
.entry-form {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.total,
.entry-form h3 {
  margin: 0;
}

.form-fields {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(12rem, 1fr));
  gap: var(--space-3) var(--space-4);
}

.field {
  display: flex;
  flex-direction: column;
  gap: var(--space-1);

  label {
    font-size: var(--font-size-sm);
    font-weight: 500;
  }
}

.form-footer {
  display: flex;
  justify-content: flex-end;
  gap: var(--space-2);
}
</style>
