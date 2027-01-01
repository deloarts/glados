<script setup lang="ts">
// Setup, time per piece and unattended share of one step, side by side for a
// narrow panel. The host holds the values and saves them.
import { useId } from 'vue'
import { useI18n } from 'vue-i18n'

import { MAX_ESTIMATE_MINUTES } from '@/shared/utils/estimates'

import type { StepTimesForm } from '../composables/useRowStepTimes'

defineProps<{
  /** Names the step above its fields, for a position with several steps. */
  caption?: string
}>()

const times = defineModel<StepTimesForm>({ required: true })

const { t } = useI18n()
// Prefixes the ids that tie each label to its control.
const uid = useId()

function set(patch: Partial<StepTimesForm>): void {
  times.value = { ...times.value, ...patch }
}
</script>

<template>
  <div
    class="step-times"
    :class="{ 'step-times--inline': !caption }"
    role="group"
    :aria-label="caption ?? t('production.lots.listManage.stepTimes')"
    data-testid="step-times"
  >
    <span v-if="caption" class="step-times-caption">{{ caption }}</span>
    <div class="step-times-fields">
      <FloatLabel variant="on" class="step-times-setup">
        <InputNumber
          :model-value="times.estimated_setup_minutes"
          :input-id="`${uid}-setup`"
          :min="0"
          :max="MAX_ESTIMATE_MINUTES"
          :max-fraction-digits="0"
          size="small"
          fluid
          @update:model-value="(v) => set({ estimated_setup_minutes: v as number | null })"
        />
        <label :for="`${uid}-setup`">{{ t('production.lots.detail.steps.setupMinutes') }}</label>
      </FloatLabel>
      <FloatLabel variant="on" class="step-times-per-piece">
        <InputNumber
          :model-value="times.estimated_minutes_per_piece"
          :input-id="`${uid}-per-piece`"
          :min="0"
          :max="MAX_ESTIMATE_MINUTES"
          :min-fraction-digits="0"
          :max-fraction-digits="2"
          size="small"
          fluid
          @update:model-value="(v) => set({ estimated_minutes_per_piece: v as number | null })"
        />
        <label :for="`${uid}-per-piece`">
          {{ t('production.lots.detail.steps.perPieceMinutes') }}
        </label>
      </FloatLabel>
      <FloatLabel variant="on" class="step-times-unattended">
        <InputNumber
          :model-value="times.unattended_share"
          :input-id="`${uid}-unattended`"
          :min="0"
          :max="100"
          :max-fraction-digits="0"
          suffix=" %"
          :placeholder="t('production.lots.detail.steps.unattendedSharePlaceholder')"
          v-tooltip.top="t('production.lots.detail.steps.unattendedShareHint')"
          size="small"
          fluid
          @update:model-value="(v) => set({ unattended_share: v as number | null })"
        />
        <label :for="`${uid}-unattended`">
          {{ t('production.lots.detail.steps.unattendedShare') }}
        </label>
      </FloatLabel>
    </div>
  </div>
</template>

<style scoped lang="scss">
.step-times {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
}

// Without a caption the fields join the row of the host, beside its own.
.step-times--inline,
.step-times--inline .step-times-fields {
  display: contents;
}

.step-times-caption {
  font-size: var(--font-size-xs);
  font-weight: 600;
}

.step-times-fields {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-3) var(--space-2);
}

// Each field is at least as wide as its label inside the empty field, so all
// of them share one line until the panel is too narrow.
.step-times-setup {
  flex: 1 1 6rem;
}

.step-times-per-piece {
  flex: 1 1 7rem;
}

.step-times-unattended {
  flex: 1 1 8.25rem;
}

.step-times-fields label {
  font-size: var(--font-size-xs);
  white-space: nowrap;
}
</style>
