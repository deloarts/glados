<script setup lang="ts">
// The hourly rates of one machine, or of labour when no machine is given:
// what an hour costs today, every rate with the day it starts, and a form
// that adds a rate or corrects one.
import { computed, reactive, ref, useId, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useConfirm } from 'openvue/useconfirm'

import { Permission } from '@/core/auth/permissions'
import { useAppToast } from '@/core/composables/useAppToast'
import { currencyInputPrefix, formatPrice } from '@/core/utils/currency'
import { formatISODate, toDateKey, todayKey, todayStart, toLocalDayStart } from '@/core/utils/dates'
import { getEmptyPlaceholder } from '@/core/utils/emptyValue'
import { extractApiError, extractApiErrorCode } from '@/core/utils/errors'
import EmptyState from '@/shared/components/EmptyState.vue'
import UserDateCell from '@/shared/components/user/UserDateCell.vue'
import { useMissingPermission } from '@/shared/composables/useMissingPermission'
import { useSubmitAction } from '@/shared/composables/useSubmitAction'
import { HelpDrawer } from '@/shared/help'

import {
  createCostRate,
  deleteCostRate,
  getCostRates,
  getCurrentCostRates,
  updateCostRate,
} from '../api/costRates'

import type {
  CostRateKind,
  CostRateResponse,
  CurrentCostRatesResponse,
} from '../types/costRateResponse'

interface Props {
  // The machine whose rates are shown; none shows the labour rates.
  machine?: { id: number; internal_name: string } | null
}

const props = withDefaults(defineProps<Props>(), { machine: null })
const emit = defineEmits<{ changed: [] }>()
const visible = defineModel<boolean>('visible', { default: false })

const { t } = useI18n()
const uid = useId()
const toast = useAppToast()
const confirm = useConfirm()
const { missing } = useMissingPermission()
const blockedReason = computed(() => missing(Permission.WRITE_COSTS))
const explainVisible = ref(false)

const labourKind = ref<CostRateKind>('production_labour')
const kind = computed<CostRateKind>(() => (props.machine ? 'machine' : labourKind.value))
const labourOptions = computed(() =>
  (['production_labour', 'engineering_labour'] as const).map((value) => ({
    value,
    label: t(`productionMachines.costRates.kinds.${value}`),
  })),
)
const title = computed(() =>
  props.machine
    ? t('productionMachines.costRates.machineTitle', { name: props.machine.internal_name })
    : t('productionMachines.costRates.labourTitle'),
)

const rates = ref<CostRateResponse[]>([])
const current = ref<CurrentCostRatesResponse | null>(null)
const loading = ref(false)

const machineNow = computed(
  () => current.value?.machines.find((m) => m.machine_id === props.machine?.id) ?? null,
)
// The list is sorted by start, newest first, so the first one that has
// started is the one in force.
const activeId = computed(() => rates.value.find((r) => r.valid_from <= todayKey())?.id ?? null)

// Counts the loads, so a slow answer for an earlier machine or kind is dropped.
let loadCount = 0

async function load(): Promise<void> {
  const count = ++loadCount
  loading.value = true
  try {
    const [history, now] = await Promise.all([
      getCostRates(kind.value, props.machine?.id ?? null),
      getCurrentCostRates(),
    ])
    if (count !== loadCount) return
    rates.value = history
    current.value = now
  } catch (e) {
    if (count !== loadCount) return
    toast.error(extractApiError(e) ?? t('productionMachines.errors.unknown'))
  } finally {
    if (count === loadCount) loading.value = false
  }
}

const editingId = ref<number | null>(null)
const form = reactive<{ validFrom: Date | null; amount: number | null; note: string }>({
  validFrom: null,
  amount: null,
  note: '',
})
// Finished work was costed with the rate being corrected, so only its note
// may still change.
const editingInUse = computed(
  () => rates.value.find((r) => r.id === editingId.value)?.in_use ?? false,
)

function deleteBlocked(rate: CostRateResponse): string {
  if (blockedReason.value) return blockedReason.value
  return rate.in_use ? t('productionMachines.costRates.inUse') : ''
}

function knownError(e: unknown): string | null {
  switch (extractApiErrorCode(e)) {
    case 'CostRateDayTakenError':
      return t('productionMachines.costRates.errors.dayTaken')
    case 'CostRateInUseError':
      return t('productionMachines.costRates.inUse')
    default:
      return null
  }
}

const { submitting, errorMessage, run } = useSubmitAction(knownError)

function resetForm(): void {
  editingId.value = null
  errorMessage.value = null
  Object.assign(form, { validFrom: todayStart(), amount: null, note: '' })
}

watch([visible, kind, () => props.machine?.id], ([isVisible]) => {
  if (!isVisible) return
  rates.value = []
  current.value = null
  resetForm()
  void load()
})

function onEdit(rate: CostRateResponse): void {
  errorMessage.value = null
  editingId.value = rate.id
  Object.assign(form, {
    validFrom: toLocalDayStart(rate.valid_from),
    amount: rate.amount / 100,
    note: rate.note ?? '',
  })
}

async function onSubmit(): Promise<void> {
  const { validFrom, amount } = form
  if (!validFrom || !amount) {
    errorMessage.value = t('productionMachines.costRates.errors.required')
    return
  }
  await run(async () => {
    const payload = {
      valid_from: toDateKey(validFrom),
      amount: Math.round(amount * 100),
      note: form.note.trim() || null,
    }
    if (editingId.value !== null) await updateCostRate(editingId.value, payload)
    else await createCostRate({ ...payload, kind: kind.value, machine_id: props.machine?.id ?? null })
    resetForm()
    emit('changed')
    await load()
  }, t('productionMachines.errors.unknown'))
}

function onDelete(rate: CostRateResponse): void {
  async function onAccept(): Promise<void> {
    try {
      await deleteCostRate(rate.id)
      if (editingId.value === rate.id) resetForm()
      emit('changed')
    } catch (e) {
      toast.error(knownError(e) ?? extractApiError(e) ?? t('productionMachines.errors.unknown'))
    }
    await load()
  }

  confirm.require({
    message: t('productionMachines.costRates.deleteConfirm', {
      amount: formatPrice(rate.amount),
      date: formatISODate(rate.valid_from),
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
      <div class="cost-rates-header">
        <span class="p-dialog-title">{{ title }}</span>
        <Button
          type="button"
          class="cost-rates-explain-button"
          icon="mdi mdi-help"
          :aria-label="t('productionMachines.costRates.explain')"
          severity="secondary"
          rounded
          text
          v-tooltip.bottom="t('productionMachines.costRates.explain')"
          @click="explainVisible = true"
        />
      </div>
    </template>

    <div class="cost-rates">
      <SelectButton
        v-if="!machine"
        v-model="labourKind"
        :options="labourOptions"
        option-label="label"
        option-value="value"
        :allow-empty="false"
        :aria-label="title"
      />

      <dl v-if="machine" class="hourly" data-testid="cost-rates-now">
        <div>
          <dt>{{ t('productionMachines.costRates.withoutStaff') }}</dt>
          <dd>{{ formatPrice(machineNow?.without_staff ?? null) }}</dd>
        </div>
        <div>
          <dt>{{ t('productionMachines.costRates.withStaff') }}</dt>
          <dd>{{ formatPrice(machineNow?.with_staff ?? null) }}</dd>
        </div>
      </dl>
      <p v-if="machine" class="field-hint">
        {{
          machineNow && machineNow.with_staff === null
            ? t('productionMachines.costRates.labourMissing')
            : t('productionMachines.costRates.withStaffHint')
        }}
      </p>
      <p v-else class="field-hint">{{ t(`productionMachines.costRates.hints.${labourKind}`) }}</p>

      <DataTable :value="rates" size="small" data-key="id" :loading="loading">
        <Column :header="t('productionMachines.costRates.validFrom')">
          <template #body="{ data }">
            <span class="valid-from">
              {{ formatISODate((data as CostRateResponse).valid_from) }}
              <Tag
                v-if="(data as CostRateResponse).id === activeId"
                severity="success"
                :value="t('productionMachines.costRates.active')"
                data-testid="cost-rate-active"
              />
            </span>
          </template>
        </Column>
        <Column :header="t('productionMachines.costRates.perHour')">
          <template #body="{ data }">{{ formatPrice((data as CostRateResponse).amount) }}</template>
        </Column>
        <Column :header="t('productionMachines.columns.note')">
          <template #body="{ data }">{{
            (data as CostRateResponse).note ?? getEmptyPlaceholder()
          }}</template>
        </Column>
        <Column :header="t('productionMachines.columns.created')">
          <template #body="{ data }">
            <UserDateCell
              :date="(data as CostRateResponse).created"
              :user-id="(data as CostRateResponse).creator_id"
              :name="(data as CostRateResponse).creator_full_name"
            />
          </template>
        </Column>
        <Column style="width: 6rem">
          <template #body="{ data }">
            <div class="row-actions">
              <Button
                icon="mdi mdi-pencil"
                size="small"
                severity="secondary"
                text
                :disabled="!!blockedReason"
                v-tooltip.top.focus="t('productionMachines.costRates.correct')"
                :aria-label="t('productionMachines.costRates.correct')"
                @click="onEdit(data as CostRateResponse)"
              />
              <span v-tooltip.top="deleteBlocked(data as CostRateResponse) || undefined">
                <Button
                  icon="mdi mdi-delete-outline"
                  size="small"
                  severity="danger"
                  text
                  :disabled="!!deleteBlocked(data as CostRateResponse)"
                  v-tooltip.top.focus="t('common.delete')"
                  :aria-label="t('common.delete')"
                  @click="onDelete(data as CostRateResponse)"
                />
              </span>
            </div>
          </template>
        </Column>
        <template #empty>
          <EmptyState :message="t('productionMachines.costRates.empty')" />
        </template>
      </DataTable>

      <form class="rate-form" @submit.prevent="onSubmit">
        <h3>
          {{
            editingId === null
              ? t('productionMachines.costRates.add')
              : t('productionMachines.costRates.correct')
          }}
        </h3>
        <div class="form-fields">
          <div class="field">
            <label :for="`${uid}-from`">{{ t('productionMachines.costRates.validFrom') }} *</label>
            <DatePicker
              v-model="form.validFrom"
              :input-id="`${uid}-from`"
              :disabled="!!blockedReason || editingInUse"
              show-icon
              fluid
            />
          </div>
          <div class="field">
            <label :for="`${uid}-amount`">{{ t('productionMachines.costRates.perHour') }} *</label>
            <InputNumber
              v-model="form.amount"
              :input-id="`${uid}-amount`"
              :min="0"
              :max="100000"
              :min-fraction-digits="2"
              :max-fraction-digits="2"
              :prefix="currencyInputPrefix()"
              :disabled="!!blockedReason || editingInUse"
              fluid
            />
          </div>
          <div class="field">
            <label :for="`${uid}-note`">{{ t('productionMachines.columns.note') }}</label>
            <InputText
              :id="`${uid}-note`"
              v-model="form.note"
              :disabled="!!blockedReason"
              fluid
            />
          </div>
        </div>
        <p v-if="editingInUse" class="field-hint" data-testid="cost-rate-in-use">
          {{ t('productionMachines.costRates.inUse') }}
        </p>
        <Message v-if="errorMessage" severity="error" data-testid="cost-rate-error">{{ errorMessage }}</Message>
        <div class="form-footer">
          <Button
            v-if="editingId !== null"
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
              data-testid="cost-rate-save"
            />
          </span>
        </div>
      </form>
    </div>

    <template #footer>
      <Button :label="t('common.close')" severity="secondary" @click="visible = false" />
    </template>
  </Dialog>
  <HelpDrawer v-model:visible="explainVisible" slug="resources/machines" anchor="hourly-rates" />
</template>

<style scoped lang="scss">
.cost-rates-header {
  display: flex;
  flex: 1 1 auto;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-4);
  min-width: 0;
}

.cost-rates-explain-button :deep(.mdi) {
  font-size: var(--font-size-sm);
}

.cost-rates,
.rate-form {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.cost-rates p,
.rate-form h3 {
  margin: 0;
}

.hourly {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-6);
  margin: 0;

  dt {
    font-size: var(--font-size-sm);
    color: var(--p-text-muted-color);
  }

  dd {
    margin: 0;
    font-size: var(--font-size-lg);
    font-weight: 600;
  }
}

.valid-from {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2);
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
