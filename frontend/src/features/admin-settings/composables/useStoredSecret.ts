import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import { extractApiError, extractApiErrorCode } from '@/core/utils/errors'

/** What a settings form keeps for the system it connects to. */
export type StoredSecretKind = 'password' | 'apiKey' | 'token'

interface StoredSecretState {
  /** Whether a secret is stored; the forms never receive its value. */
  stored: boolean
  savedAddress: string
  address: string
  /** What the user typed into the secret's field. */
  typed: string
}

function normalised(address: string): string {
  return address.trim().replace(/\/+$/, '')
}

/**
 * The stored secret of a connection form. The backend sends it only to the
 * address it was entered for, so a changed address needs it again. The form
 * shows `secretRequired` under the field and blocks saving and testing with
 * it, which is empty while nothing is missing.
 */
export function useStoredSecret(kind: StoredSecretKind, state: () => StoredSecretState) {
  const { t } = useI18n()

  const secretRequired = computed(() => {
    const { stored, savedAddress, address, typed } = state()
    const next = normalised(address)
    const missing = stored && !typed.trim() && next !== '' && next !== normalised(savedAddress)
    return missing ? t(`adminSettings.errors.secretRequired.${kind}`) : ''
  })

  /** The message of a failed save or test, for a request the form let through. */
  function secretErrorDetail(err: unknown): string | null {
    if (extractApiErrorCode(err) === 'StoredSecretRequiredError') {
      return t(`adminSettings.errors.secretRequired.${kind}`)
    }
    return extractApiError(err)
  }

  return { secretRequired, secretErrorDetail }
}
