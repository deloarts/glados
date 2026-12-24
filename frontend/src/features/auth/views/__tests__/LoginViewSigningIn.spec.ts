import { describe, it, expect, vi, beforeEach } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

// The next page never finishes opening, so every test looks at the card in
// the moment between an accepted sign-in and the navigation.
const pushMock = vi.fn<(...args: unknown[]) => Promise<unknown>>()
const loginMock = vi.fn<(...args: unknown[]) => Promise<unknown>>()
const verifyTotpMock = vi.fn<(...args: unknown[]) => Promise<unknown>>()
const refreshMock = vi.fn<() => Promise<void>>(
  () => new Promise<void>((resolve) => setTimeout(resolve, 0)),
)

vi.mock('vue-router', () => ({
  useRouter: () => ({ push: pushMock }),
  useRoute: () => ({ query: {} }),
}))

vi.mock('@/core/stores/currentUserStore', () => ({
  useCurrentUserStore: () => ({ refresh: refreshMock, user: null }),
}))

vi.mock('@/features/auth/api/login', () => ({
  login: (...a: unknown[]) => loginMock(...a),
  verifyTotp: (...a: unknown[]) => verifyTotpMock(...a),
}))

// jsdom has no WebAuthn; passkeys are usable, but no setup is offered.
vi.mock('../../utils/webauthn', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../utils/webauthn')>()),
  passkeysSupported: () => true,
  platformAuthenticatorAvailable: () => Promise.resolve(false),
}))

import LoginView from '../LoginView.vue'
import { useAuthStore } from '../../stores/authStore'
import { rememberUser } from '../../utils/rememberedUsers'
import { mountWithApp } from '@/test-utils/mountWithApp'

function mountLogin() {
  return mountWithApp(LoginView)
}

async function submitCredentials(wrapper: ReturnType<typeof mountLogin>) {
  await wrapper.find('#login-username').setValue('tester')
  await wrapper.find('input[type="password"]').setValue('secret')
  await wrapper.find('form').trigger('submit.prevent')
  await flushPromises()
}

/**
 * The store resets its loading and step flags as soon as a sign-in succeeds,
 * while remembering the user and opening the next page still take a moment.
 * The card keeps the step the sign-in was sent from, with its button
 * loading, until then, instead of falling back to an empty password step.
 */
describe('LoginView, while the next page opens', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    localStorage.clear()
    pushMock.mockReturnValue(new Promise(() => {}))
    verifyTotpMock.mockResolvedValue({ access_token: 'tok', token_type: 'bearer' })
  })

  it('keeps the password step with its password and a busy button', async () => {
    loginMock.mockResolvedValue({ access_token: 'tok', token_type: 'bearer' })
    const wrapper = mountLogin()

    await submitCredentials(wrapper)
    await vi.waitFor(() => expect(pushMock).toHaveBeenCalledWith('/dashboard'))
    await flushPromises()

    expect(useAuthStore().loading).toBe(false)
    expect(wrapper.find<HTMLInputElement>('input[type="password"]').element.value).toBe('secret')
    expect(wrapper.find('.login-submit').attributes('disabled')).toBeDefined()
  })

  it('keeps the two-factor step with its busy button after an accepted code', async () => {
    loginMock.mockResolvedValue({ totp_required: true, partial_token: 'partial' })
    const wrapper = mountLogin()
    await submitCredentials(wrapper)

    wrapper.findComponent({ name: 'InputOtp' }).vm.$emit('update:modelValue', '123456')
    await vi.waitFor(() => expect(pushMock).toHaveBeenCalledWith('/dashboard'))
    await flushPromises()

    expect(useAuthStore().totpRequired).toBe(false)
    expect(wrapper.findComponent({ name: 'InputOtp' }).exists()).toBe(true)
    expect(wrapper.find('#login-username').exists()).toBe(false)
    expect(wrapper.find('.login-submit').attributes('disabled')).toBeDefined()
  })

  it('keeps the remembered account with its busy button after a passkey sign-in', async () => {
    rememberUser({ username: 'alice', fullName: 'Alice Smith', credentialId: 'AQI' })
    const wrapper = mountLogin()
    await flushPromises()
    vi.spyOn(useAuthStore(), 'loginWithPasskey').mockResolvedValue('signed_in')

    await wrapper.find('[data-testid="login-chooser-sign-in"]').trigger('click')
    await flushPromises()

    expect(pushMock).toHaveBeenCalledWith('/dashboard')
    const signIn = wrapper.find('[data-testid="login-chooser-sign-in"]')
    expect(signIn.exists()).toBe(true)
    expect(signIn.attributes('disabled')).toBeDefined()
    expect(wrapper.find('#login-chooser-password').exists()).toBe(false)
  })

  it('lets the step go again when the sign-in is refused', async () => {
    loginMock.mockRejectedValue(new Error('refused'))
    const wrapper = mountLogin()

    await submitCredentials(wrapper)

    expect(pushMock).not.toHaveBeenCalled()
    expect(wrapper.find('.login-submit').attributes('disabled')).toBeUndefined()
  })
})
