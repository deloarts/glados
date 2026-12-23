<script setup lang="ts">
// Moves an order to a lane and a day, as a drop on the board does, for
// those who use the keyboard. On a machine or the manual lane the order is
// pinned and committed for the day; on a pool the scheduler picks the member
// and the day again.
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { startOfDay, toDateKey, toDayKey, todayStart } from '@/core/utils/dates'
import { extractApiError } from '@/core/utils/errors'
import FormField from '@/shared/components/forms/FormField.vue'
import { HelpButton } from '@/shared/help'
import { isDropLane } from '../utils/planningBoardLanes'

import type { BoardLane } from '../utils/planningBoardLanes'
import type { BoardMove } from '../composables/useBoardPlacement'
import type { ScheduleBoardOrderResponse } from '../../types/scheduleBoardResponse'

const props = defineProps<{
  order: ScheduleBoardOrderResponse
  // The lane the order is listed on.
  from: BoardLane
  lanes: BoardLane[]
  // Saves the move; rejects when the server refuses it.
  place: (move: BoardMove) => Promise<void>
}>()

const visible = defineModel<boolean>('visible', { default: false })

const { t } = useI18n()

const laneOptions = computed(() =>
  props.lanes.filter(isDropLane).map((lane) => ({
    key: lane.key,
    label: lane.poolId !== null ? t('productionPlanning.board.move.poolOption', { name: lane.name }) : lane.name,
  })),
)

const laneKey = ref(props.from.key)
const day = ref<Date | null>(null)
const saving = ref(false)
const errorMessage = ref<string | null>(null)

const lane = computed(() => props.lanes.find((candidate) => candidate.key === laneKey.value) ?? null)
const toPool = computed(() => lane.value?.poolId != null)
const canSave = computed(() => lane.value !== null && (toPool.value || day.value !== null))

// Starts from where the order is: its lane and its start day, today when
// that has passed.
watch(
  visible,
  (isVisible) => {
    if (!isVisible) return
    const today = todayStart()
    const start = props.order.planned_start ? new Date(`${toDayKey(props.order.planned_start)}T00:00:00`) : today
    laneKey.value = props.from.key
    day.value = start < today ? today : start
    errorMessage.value = null
  },
  { immediate: true },
)

async function onSave(): Promise<void> {
  if (!lane.value || !canSave.value) return
  saving.value = true
  errorMessage.value = null
  try {
    await props.place({
      order: props.order,
      from: props.from,
      to: lane.value,
      day: day.value ? toDateKey(startOfDay(day.value)) : toDateKey(todayStart()),
    })
    visible.value = false
  } catch (e) {
    errorMessage.value = extractApiError(e) ?? t('common.unexpectedError')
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
      <div class="move-header">
        <span class="p-dialog-title">{{ t('productionPlanning.board.move.title', { order: order.production_order_number }) }}</span>
        <span class="move-help">
          <HelpButton slug="production/planning-moves" icon="mdi mdi-help" rounded />
        </span>
      </div>
    </template>
    <form class="move-form" @submit.prevent="onSave">
      <div class="field">
        <FormField :label="t('productionPlanning.board.move.lane')" required v-slot="{ inputId, labelId }">
          <Select
            v-model="laneKey"
            :input-id="inputId"
            :aria-labelledby="labelId"
            :options="laneOptions"
            option-label="label"
            option-value="key"
            filter
            fluid
            data-testid="planning-move-lane"
          />
        </FormField>
      </div>
      <div v-if="!toPool" class="field">
        <FormField :label="t('productionPlanning.board.move.day')" required v-slot="{ inputId }">
          <DatePicker
            v-model="day"
            :input-id="inputId"
            :min-date="todayStart()"
            fluid
            data-testid="planning-move-day"
          />
        </FormField>
        <small class="field-hint">{{ t('productionPlanning.board.move.dayHint') }}</small>
      </div>
      <p v-else class="hint">{{ t('productionPlanning.board.move.poolHint') }}</p>
    </form>

    <template #footer>
      <Message v-if="errorMessage" severity="error" :closable="false" class="footer-error">
        {{ errorMessage }}
      </Message>
      <Button :label="t('common.cancel')" severity="secondary" text :disabled="saving" @click="visible = false" />
      <Button
        :label="t('productionPlanning.board.move.save')"
        icon="mdi mdi-cursor-move"
        :loading="saving"
        :disabled="!canSave"
        data-testid="planning-move-save"
        @click="onSave"
      />
    </template>
  </Dialog>
</template>

<style scoped lang="scss">
.move-header {
  display: flex;
  flex: 1 1 auto;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-4);
  min-width: 0;
}

.move-help :deep(.mdi) {
  font-size: var(--font-size-sm);
}

.move-form {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
}

.footer-error {
  margin-right: auto;
}
</style>
