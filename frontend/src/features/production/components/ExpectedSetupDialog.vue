<script setup lang="ts">
// Enters the setup the floor expects for a queued order's run, after the
// order that stands before it on its machine now. The scheduler then plans
// the order with this setup in place of the setup estimated on its steps.
// Clearing it lets the estimated setup count again.
import { ref, useId, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { useAppToast } from '@/core/composables/useAppToast'
import { extractApiError } from '@/core/utils/errors'
import { HelpButton } from '@/shared/help'
import { setExpectedSetup } from '../api/setExpectedSetup'

import type { ProductionOrderResponse } from '../types/productionOrdersResponse'

const props = defineProps<{
  order: ProductionOrderResponse
}>()

const visible = defineModel<boolean>('visible', { default: false })

const emit = defineEmits<{
  saved: [order: ProductionOrderResponse]
}>()

const { t } = useI18n()
const toast = useAppToast()
// Prefixes the id that ties the label to its input.
const uid = useId()

const minutes = ref<number | null>(null)
const saving = ref(false)
const errorMessage = ref<string | null>(null)

watch(
  visible,
  (isVisible) => {
    if (!isVisible) return
    minutes.value = props.order.expected_setup_minutes
    errorMessage.value = null
  },
  { immediate: true },
)

async function save(value: number | null): Promise<void> {
  saving.value = true
  errorMessage.value = null
  try {
    const saved = await setExpectedSetup(props.order.id, {
      expected_setup_minutes: value,
      expected_edit_version: props.order.edit_version,
    })
    toast.success(
      props.order.production_order_number,
      value === null
        ? t('productionQueue.expectedSetup.cleared')
        : t('productionQueue.expectedSetup.saved', { minutes: value }),
    )
    emit('saved', saved)
    visible.value = false
  } catch (e) {
    errorMessage.value = extractApiError(e) ?? t('productionQueue.expectedSetup.failed')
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
      <div class="expected-setup-header">
        <span class="p-dialog-title">{{ t('productionQueue.expectedSetup.title', { order: order.production_order_number }) }}</span>
        <span class="expected-setup-help">
          <HelpButton slug="production/expected-setup" icon="mdi mdi-help" rounded />
        </span>
      </div>
    </template>
    <div class="expected-setup-body">
      <p class="expected-setup-hint">{{ t('productionQueue.expectedSetup.hint') }}</p>
      <label :for="`${uid}-minutes`" class="expected-setup-label">
        {{ t('productionQueue.expectedSetup.minutes') }}
      </label>
      <InputNumber
        v-model="minutes"
        :input-id="`${uid}-minutes`"
        :min="0"
        :max="1440"
        :use-grouping="false"
        suffix=" min"
        data-testid="expected-setup-minutes"
      />
    </div>

    <template #footer>
      <Message v-if="errorMessage" severity="error" class="footer-error" :closable="false">
        {{ errorMessage }}
      </Message>
      <Button
        :label="t('common.cancel')"
        severity="secondary"
        text
        :disabled="saving"
        @click="visible = false"
      />
      <Button
        v-if="order.expected_setup_minutes !== null"
        :label="t('productionQueue.expectedSetup.clear')"
        severity="secondary"
        :disabled="saving"
        data-testid="expected-setup-clear"
        @click="save(null)"
      />
      <Button
        :label="t('common.save')"
        icon="mdi mdi-content-save"
        :loading="saving"
        :disabled="minutes === null"
        data-testid="expected-setup-save"
        @click="save(minutes)"
      />
    </template>
  </Dialog>
</template>

<style scoped lang="scss">
.expected-setup-header {
  display: flex;
  flex: 1 1 auto;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-4);
  min-width: 0;
}

.expected-setup-help :deep(.mdi) {
  font-size: var(--font-size-sm);
}

.expected-setup-body {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
}

.expected-setup-hint {
  margin: 0 0 var(--space-2);
  color: var(--p-text-muted-color);
}

.expected-setup-label {
  font-weight: 600;
}

.footer-error {
  margin-right: auto;
}
</style>
