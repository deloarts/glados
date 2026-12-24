<script setup lang="ts">
import { useI18n } from 'vue-i18n'

import LoginFieldError from './LoginFieldError.vue'

// The password field of the login card, used by the plain form and under a
// remembered account. A refused sign-in is written into the field itself, see
// LoginFieldError. The field and input styles are the card's form styles,
// which LoginView owns.
const password = defineModel<string>({ required: true })

const props = defineProps<{
  id: string
  autofocus?: boolean
  /** Wrong credentials, shown in the field, or null. */
  error: string | null
  /** Counts the refused attempts, so each one plays the sweep again. */
  errorAttempt: number
}>()

const emit = defineEmits<{
  /** The error has swept out again and the field is empty. */
  errorDone: []
}>()

const { t } = useI18n()

// Only an autofocus that is wanted goes through, since a false one would still
// put the attribute on the input.
const focusAttrs = props.autofocus ? { autofocus: true } : {}
</script>

<template>
  <div class="field" :class="{ 'has-error': error }">
    <label :for="id">{{ t('login.password') }}</label>
    <div class="field-input">
      <Password
        :id="id"
        v-model="password"
        v-bind="focusAttrs"
        :feedback="false"
        toggle-mask
        autocomplete="current-password"
        input-class="w-full"
      />
      <LoginFieldError
        v-if="error"
        :key="errorAttempt"
        :message="error"
        @done="emit('errorDone')"
      />
    </div>
  </div>
</template>

<style scoped>
.field-input {
  position: relative;
}

/* While a refused sign-in shows in the field, its border takes the error
   colour and the caret hides, so it does not blink through the text; typing
   brings both back. The repeated class outranks the card's own focus style. */
/* stylelint-disable-next-line selector-disallowed-list -- the card draws its own input skin, see LoginView */
.field.has-error .field-input :deep(.p-inputtext.p-inputtext) {
  border-color: var(--auth-error-border) !important;
  caret-color: transparent;
}
</style>
