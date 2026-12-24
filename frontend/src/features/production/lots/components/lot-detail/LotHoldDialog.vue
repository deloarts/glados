<script setup lang="ts">
// Asks for the reason before a lot is put on hold. The host owns the reason
// and the request, so this dialog only collects the text and says when to save.
import { useId } from 'vue'
import { useI18n } from 'vue-i18n'

import { HelpButton } from '@/shared/help'

defineProps<{ saving: boolean }>()

const visible = defineModel<boolean>('visible', { default: false })
const reason = defineModel<string>('reason', { required: true })

const emit = defineEmits<{ submit: [] }>()

const { t } = useI18n()
const uid = useId()
</script>

<template>
  <Dialog v-model:visible="visible" modal :style="{ width: 'var(--dialog-width-sm)' }">
    <template #header>
      <div class="hold-header">
        <span class="p-dialog-title">{{ t('production.lots.detail.holdTitle') }}</span>
        <span class="hold-help">
          <HelpButton slug="production/lot-lifecycle" anchor="hold" icon="mdi mdi-help" rounded />
        </span>
      </div>
    </template>
    <div class="field">
      <label :for="`${uid}-hold-reason`">{{ t('production.lots.detail.holdReason') }} *</label>
      <Textarea v-model="reason" :id="`${uid}-hold-reason`" rows="3" auto-resize fluid />
    </div>
    <template #footer>
      <Button
        :label="t('common.cancel')"
        severity="secondary"
        outlined
        :disabled="saving"
        @click="visible = false"
      />
      <Button
        :label="t('common.save')"
        :loading="saving"
        :disabled="!reason.trim()"
        @click="emit('submit')"
      />
    </template>
  </Dialog>
</template>

<style scoped lang="scss">
// Fills the header row so the help button lands right before the close icon.
.hold-header {
  display: flex;
  flex: 1 1 auto;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-4);
  min-width: 0;
}

.hold-help :deep(.mdi) {
  font-size: var(--font-size-sm);
}
</style>
