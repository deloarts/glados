<script setup lang="ts">
import { useToast } from 'openvue/usetoast'

import type { ToastMessageOptions } from 'openvue/toast'
import type { ToastAction } from '@/core/composables/useAppToast'

const toast = useToast()

// The toast keeps any field it is given, so an action toast carries its
// button in data.
type AppToastMessage = ToastMessageOptions & { data?: ToastAction }

// The icons of OpenVue's own message, so a toast with a button looks like
// every other toast.
const SEVERITY_ICONS: Record<string, string> = {
  success: 'mdi-check',
  info: 'mdi-information-outline',
  warn: 'mdi-alert-outline',
  error: 'mdi-close-circle-outline',
}

// Runs the toast's action once and closes the toast.
function runAction(message: AppToastMessage, action: ToastAction): void {
  toast.remove(message)
  action.run()
}
</script>

<template>
  <Toast position="top-center">
    <template #message="{ message }">
      <i
        class="p-toast-message-icon mdi"
        :class="SEVERITY_ICONS[message.severity ?? 'info']"
        aria-hidden="true"
      />
      <div class="p-toast-message-text">
        <span class="p-toast-summary">{{ message.summary }}</span>
        <div v-if="message.detail" class="p-toast-detail">{{ message.detail }}</div>
      </div>
      <Button
        v-if="(message as AppToastMessage).data"
        class="toast-action"
        :label="(message as AppToastMessage).data!.label"
        severity="contrast"
        size="small"
        data-testid="toast-action"
        @click="runAction(message, (message as AppToastMessage).data!)"
      />
    </template>
  </Toast>
</template>

<style scoped lang="scss">
.toast-action {
  flex-shrink: 0;
  align-self: center;
}
</style>
