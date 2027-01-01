<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { useAppToast } from '@/core/composables/useAppToast'
import { Permission } from '@/core/auth/permissions'
import { extractApiError } from '@/core/utils/errors'
import { useMissingPermission } from '@/shared/composables/useMissingPermission'
import WeeklyHoursGrid from '@/shared/components/WeeklyHoursGrid.vue'
import { copyWeeklyHours, type WeeklyHours } from '@/shared/utils/weeklyHours'
import { HelpDrawer } from '@/shared/help'

import { getMachinePlanning } from '../api/getMachinePlanning'
import { setMachinePlanning } from '../api/setMachinePlanning'

import type { ProductionMachineResponse } from '../types/productionMachinesResponse'

interface Props {
  machine: ProductionMachineResponse | null
}

const props = defineProps<Props>()
const visible = defineModel<boolean>('visible', { default: false })

const { t } = useI18n()
// Opens the handbook page that explains this dialog.
const explainVisible = ref(false)
const toast = useAppToast()
const { missing } = useMissingPermission()
const blockedReason = computed(() => missing(Permission.WRITE_MACHINES))

const loading = ref(false)
const saving = ref(false)
const form = reactive({
  tending_load: 100,
  default_unattended_share: 0,
  plannable_share: 90,
})
// A ref, since WeeklyHoursGrid replaces the whole week on every edit.
const unattendedHours = ref<WeeklyHours>(emptyWeek())

function emptyWeek(): WeeklyHours {
  return Object.fromEntries(Array.from({ length: 7 }, (_, day) => [String(day), []]))
}

function onErrorToast(e: unknown): void {
  toast.error(extractApiError(e) ?? t('productionMachines.errors.unknown'))
}

// The machine the form shows. Nothing can be saved until its values are here.
const loadedId = ref<number | null>(null)

watch(visible, async (isVisible) => {
  if (!isVisible || !props.machine) return
  const { id } = props.machine
  // The answer for a machine that was closed meanwhile must not fill the form of the next one.
  const isOpen = () => visible.value && props.machine?.id === id
  loadedId.value = null
  loading.value = true
  try {
    const planning = await getMachinePlanning(id)
    if (!isOpen()) return
    form.tending_load = planning.tending_load
    form.default_unattended_share = planning.default_unattended_share
    form.plannable_share = planning.plannable_share
    unattendedHours.value = copyWeeklyHours(planning.unattended_weekly_hours as WeeklyHours)
    loadedId.value = id
  } catch (e) {
    if (!isOpen()) return
    onErrorToast(e)
    visible.value = false
  } finally {
    if (props.machine?.id === id) loading.value = false
  }
})

async function onSave(): Promise<void> {
  if (!props.machine) return
  saving.value = true
  try {
    await setMachinePlanning(props.machine.id, {
      ...form,
      unattended_weekly_hours: copyWeeklyHours(unattendedHours.value),
    })
    toast.success(t('adminSettings.saved'))
    visible.value = false
  } catch (e) {
    onErrorToast(e)
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    :style="{ width: 'var(--dialog-width-md)' }"
  >
    <template #header>
      <div class="planning-header">
        <span class="p-dialog-title">{{ t('productionMachines.planning.title', { name: machine?.internal_name ?? '' }) }}</span>
        <Button
          type="button"
          class="planning-explain-button"
          icon="mdi mdi-help"
          :aria-label="t('productionMachines.planning.explain')"
          severity="secondary"
          rounded
          text
          v-tooltip.bottom="t('productionMachines.planning.explain')"
          @click="explainVisible = true"
        />
      </div>
    </template>
    <div v-if="!loading" class="planning-dialog">
      <div class="form-fields">
        <div class="field">
          <label for="mp-tending-load">{{ t('productionMachines.planning.tendingLoad') }}</label>
          <InputNumber
            v-model="form.tending_load"
            input-id="mp-tending-load"
            :min="0"
            :max="100"
            suffix=" %"
            :disabled="!!blockedReason"
            fluid
          />
          <span class="field-hint">{{ t('productionMachines.planning.tendingLoadHint') }}</span>
        </div>
        <div class="field">
          <label for="mp-unattended-share">{{
            t('productionMachines.planning.defaultUnattendedShare')
          }}</label>
          <InputNumber
            v-model="form.default_unattended_share"
            input-id="mp-unattended-share"
            :min="0"
            :max="100"
            suffix=" %"
            :disabled="!!blockedReason"
            fluid
          />
          <span class="field-hint">{{
            t('productionMachines.planning.defaultUnattendedShareHint')
          }}</span>
        </div>
        <div class="field">
          <label for="mp-plannable-share">{{
            t('productionMachines.planning.plannableShare')
          }}</label>
          <InputNumber
            v-model="form.plannable_share"
            input-id="mp-plannable-share"
            :min="0"
            :max="100"
            suffix=" %"
            :disabled="!!blockedReason"
            fluid
          />
          <span class="field-hint">{{ t('productionMachines.planning.laterHint') }}</span>
        </div>
      </div>

      <div class="settings-section">
        <h3>{{ t('productionMachines.planning.unattendedHours') }}</h3>
        <p class="field-hint">{{ t('productionMachines.planning.unattendedHoursHint') }}</p>
        <WeeklyHoursGrid v-model:hours="unattendedHours" :disabled="!!blockedReason" />
      </div>
    </div>

    <template #footer>
      <Button
        :label="t('common.cancel')"
        severity="secondary"
        :disabled="saving"
        @click="visible = false"
      />
      <span v-tooltip.top="blockedReason || undefined">
        <Button
          :label="t('common.save')"
          icon="mdi mdi-content-save"
          :loading="saving"
          :disabled="!!blockedReason || loading || loadedId !== machine?.id"
          data-testid="machine-planning-save"
          @click="onSave"
        />
      </span>
    </template>
  </Dialog>
  <HelpDrawer v-model:visible="explainVisible" slug="resources/machines" anchor="planning" />
</template>

<style scoped lang="scss">
.planning-header {
  display: flex;
  flex: 1 1 auto;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-4);
  min-width: 0;
}

.planning-explain-button :deep(.mdi) {
  font-size: var(--font-size-sm);
}

.planning-dialog {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.form-fields {
  display: grid;
  grid-template-columns: 1fr 1fr;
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

.settings-section h3 {
  margin: 0 0 var(--space-2);
}
</style>
