<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { Permission } from '@/core/auth/permissions'
import { usePermissions } from '@/core/composables/usePermissions'
import { useCurrentUserStore } from '@/core/stores/currentUserStore'
import { extractApiError } from '@/core/utils/errors'
import { useMissingPermission } from '@/shared/composables/useMissingPermission'
import { HelpDrawer } from '@/shared/help'

import { updatePerson } from '../api/people'
import { canChangePresence } from '../utils/crewRights'

import type { CrewResponse, PersonResponse, ShiftResponse } from '../types/crewTypes'

interface Props {
  person: PersonResponse | null
  shifts: ShiftResponse[]
  crews: CrewResponse[]
}

const props = defineProps<Props>()

const emit = defineEmits<{
  saved: [person: PersonResponse]
}>()

const visible = defineModel<boolean>('visible', { default: false })

const { t } = useI18n()
// Opens the handbook page that explains this dialog.
const explainVisible = ref(false)
const { hasPermission } = usePermissions()
const { missing } = useMissingPermission()
const currentUser = useCurrentUserStore()

const form = reactive({
  default_shift_id: null as number | null,
  max_daily_minutes: null as number | null,
  plannable_share: 70,
})
const saving = ref(false)
const errorMessage = ref<string | null>(null)

watch(
  () => [visible.value, props.person] as const,
  ([open, person]) => {
    if (!open || !person) return
    form.default_shift_id = person.default_shift_id
    form.max_daily_minutes = person.max_daily_minutes
    form.plannable_share = person.plannable_share
    errorMessage.value = null
  },
  { immediate: true },
)

// The default shift is open to a lead of one of the person's crews; the
// daily maximum and the plannable share are planning figures and need
// write:crews.
const canChangeShift = computed(
  () =>
    !!props.person &&
    canChangePresence(hasPermission, props.person, currentUser.user?.id, props.crews),
)
const canChangeFigures = computed(() => hasPermission(Permission.WRITE_CREWS))
const figuresBlocked = computed(() => missing(Permission.WRITE_CREWS))

// Archived shifts stay pickable only while the person still has one.
const shiftOptions = computed(() =>
  props.shifts.filter((s) => !s.archived || s.id === props.person?.default_shift_id),
)

async function onSave(): Promise<void> {
  if (!props.person) return
  saving.value = true
  errorMessage.value = null
  try {
    const saved = await updatePerson(props.person.user_id, {
      default_shift_id: form.default_shift_id,
      max_daily_minutes: form.max_daily_minutes,
      plannable_share: form.plannable_share,
    })
    emit('saved', saved)
    visible.value = false
  } catch (e) {
    errorMessage.value = extractApiError(e) ?? t('crews.people.errors.unknown')
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    :style="{ width: 'var(--dialog-width-sm)' }"
  >
    <template #header>
      <div class="planning-header">
        <span class="p-dialog-title">{{ t('crews.people.planning.title', { name: person?.full_name ?? '' }) }}</span>
        <Button
          type="button"
          class="planning-explain-button"
          icon="mdi mdi-help"
          :aria-label="t('crews.people.planning.explain')"
          severity="secondary"
          rounded
          text
          v-tooltip.bottom="t('crews.people.planning.explain')"
          @click="explainVisible = true"
        />
      </div>
    </template>
    <form class="planning-form" @submit.prevent="onSave">
      <div class="field" v-tooltip="canChangeShift ? undefined : t('crews.people.planning.hints.presence')">
        <label for="person-shift">{{ t('crews.people.planning.fields.shift') }}</label>
        <Select
          input-id="person-shift"
          v-model="form.default_shift_id"
          :options="shiftOptions"
          option-label="name"
          option-value="id"
          show-clear
          fluid
          :disabled="!canChangeShift"
          :placeholder="t('crews.people.planning.fields.shiftPlaceholder')"
          :aria-label="t('crews.people.planning.fields.shift')"
        />
        <small class="hint">{{ t('crews.people.planning.hints.shift') }}</small>
      </div>
      <div class="field" v-tooltip="figuresBlocked || undefined">
        <label for="person-max">{{ t('crews.people.planning.fields.maxDaily') }}</label>
        <InputNumber
          input-id="person-max"
          v-model="form.max_daily_minutes"
          :min="1"
          :max="1440"
          :use-grouping="false"
          fluid
          :disabled="!canChangeFigures"
          :placeholder="t('crews.people.planning.fields.maxDailyPlaceholder')"
        />
      </div>
      <div class="field" v-tooltip="figuresBlocked || undefined">
        <label for="person-share">{{ t('crews.people.planning.fields.share') }}</label>
        <InputNumber
          input-id="person-share"
          v-model="form.plannable_share"
          :min="0"
          :max="100"
          :max-fraction-digits="1"
          fluid
          :disabled="!canChangeFigures"
        />
        <small class="hint">{{ t('crews.people.planning.hints.share') }}</small>
      </div>

      <Message v-if="errorMessage" severity="error">{{ errorMessage }}</Message>

      <div class="form-footer">
        <Button
          type="button"
          :label="t('common.cancel')"
          severity="secondary"
          :disabled="saving"
          @click="visible = false"
        />
        <Button
          type="submit"
          :label="t('common.save')"
          :loading="saving"
          :disabled="!canChangeShift && !canChangeFigures"
        />
      </div>
    </form>
  </Dialog>
  <HelpDrawer v-model:visible="explainVisible" slug="resources/crew-people" anchor="planning" />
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

.planning-form {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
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

.hint {
  color: var(--p-text-muted-color);
}
</style>
