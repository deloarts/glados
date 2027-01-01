import { computed, ref, watch, type Ref } from 'vue'
import { useI18n } from 'vue-i18n'

import { useAuthStore } from '../stores/authStore'

/** Why the user landed on the login page, as currentUserStore writes it into the route. */
const BOUNCE_MESSAGES: Record<string, string> = {
  expired: 'login.errors.sessionExpired',
  maintenance: 'login.errors.maintenanceLockout',
  unconfirmed: 'login.errors.logoutUnconfirmed',
}

/**
 * The sign-in error the login card shows under the credentials. The reason
 * of a bounce shows until the store reports an error of its own. Wrong credentials are
 * not among them: those show in the password field, see useLoginFieldError.
 */
export function useLoginErrorMessage(bounceReason: Ref<unknown>) {
  const { t } = useI18n()
  const authStore = useAuthStore()

  return computed(() => {
    const bounce = BOUNCE_MESSAGES[String(bounceReason.value)]
    if (bounce && !authStore.error) return t(bounce)

    switch (authStore.error) {
      case 'inactive':
        return t('login.errors.inactive')
      case 'local_login_disabled':
        return t('login.errors.localLoginDisabled')
      case 'locked_out':
        return authStore.lockoutSeconds
          ? t('login.errors.lockedOutFor', {
              count: Math.max(1, Math.ceil(authStore.lockoutSeconds / 60)),
            })
          : t('login.errors.lockedOut')
      case 'maintenance':
        return t('login.errors.maintenance')
      case 'unknown':
        return t('login.errors.unknown')
      default:
        return null
    }
  })
}

/**
 * Wrong credentials, written into the password field for a moment rather than
 * under the form. `showFieldError` empties the field and shows the error after
 * a refused sign-in; it goes again when the field has handed itself back
 * (`hideFieldError`) or as soon as anything is typed. `wrongPasswordOnly` says
 * the username is fixed, as under a remembered account, so only the password
 * can be wrong.
 */
export function useLoginFieldError(password: Ref<string>, wrongPasswordOnly: () => boolean) {
  const { t } = useI18n()
  const authStore = useAuthStore()

  const shown = ref(false)
  // Counts the refused attempts, so each one plays the sweep again.
  const fieldErrorAttempt = ref(0)

  watch(password, (value) => {
    if (value) shown.value = false
  })

  const fieldError = computed(() => {
    if (!shown.value) return null
    return t(
      wrongPasswordOnly() ? 'login.errors.wrongPasswordShort' : 'login.errors.invalidCredentialsShort',
    )
  })

  function showFieldError() {
    if (authStore.error !== 'invalid_credentials') return
    password.value = ''
    fieldErrorAttempt.value++
    shown.value = true
  }

  function hideFieldError() {
    shown.value = false
  }

  return { fieldError, fieldErrorAttempt, showFieldError, hideFieldError }
}

/** Why the last passkey sign-in failed, or null. */
export function usePasskeyErrorMessage() {
  const { t } = useI18n()
  const authStore = useAuthStore()

  return computed(() => {
    switch (authStore.passkeyError) {
      case 'rejected':
        return t('login.passkey.errors.rejected')
      case 'password_required':
        return t('login.passkey.errors.passwordRequired')
      case 'inactive':
        return t('login.errors.inactive')
      case 'maintenance':
        return t('login.errors.maintenance')
      case 'unknown':
        return t('login.passkey.errors.unknown')
      default:
        return null
    }
  })
}

/** Why the last two-factor code was refused, or null. */
export function useTotpErrorMessage() {
  const { t } = useI18n()
  const authStore = useAuthStore()

  return computed(() => {
    switch (authStore.totpError) {
      case 'invalid_code':
        return t('login.totp.errors.invalidCode')
      case 'expired':
        return t('login.totp.errors.expired')
      case 'unknown':
        return t('login.totp.errors.unknown')
      default:
        return null
    }
  })
}
