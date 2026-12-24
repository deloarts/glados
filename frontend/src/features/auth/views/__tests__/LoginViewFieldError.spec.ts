import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

const loginMock = vi.fn<(...args: unknown[]) => Promise<unknown>>()

vi.mock('vue-router', () => ({
  useRouter: () => ({ push: vi.fn<(to: unknown) => Promise<void>>() }),
  useRoute: () => ({ query: {} }),
}))

vi.mock('@/core/stores/currentUserStore', () => ({
  useCurrentUserStore: () => ({ refresh: vi.fn<() => Promise<void>>(), user: null }),
}))

vi.mock('@/features/auth/api/login', () => ({
  login: (...a: unknown[]) => loginMock(...a),
  verifyTotp: vi.fn<(...args: unknown[]) => Promise<unknown>>(),
}))

// jsdom has no WebAuthn; no passkey setup is offered.
vi.mock('../../utils/webauthn', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../utils/webauthn')>()),
  passkeysSupported: () => true,
  platformAuthenticatorAvailable: () => Promise.resolve(false),
}))

import LoginView from '../LoginView.vue'
import { rememberUser } from '../../utils/rememberedUsers'
import { mountWithApp } from '@/test-utils/mountWithApp'

const REFUSED = { isAxiosError: true, response: { status: 401, data: {} } }

function passwordInput(wrapper: ReturnType<typeof mountWithApp>) {
  return wrapper.find<HTMLInputElement>('input[type="password"]')
}

/**
 * Wrong credentials are written into the emptied password field for a moment
 * instead of a message under the form, and hand the empty field back after.
 */
describe('LoginView, wrong credentials', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    localStorage.clear()
    loginMock.mockRejectedValue(REFUSED)
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  async function submitWrongCredentials() {
    const wrapper = mountWithApp(LoginView)
    await wrapper.find('#login-username').setValue('tester')
    await passwordInput(wrapper).setValue('wrong')
    await wrapper.find('form').trigger('submit.prevent')
    await flushPromises()
    return wrapper
  }

  it('shows them in the emptied password field, not under the form', async () => {
    const wrapper = await submitWrongCredentials()

    expect(passwordInput(wrapper).element.value).toBe('')
    expect(wrapper.find('[role="alert"]').text()).toBe('Wrong username or password')
    expect(wrapper.findComponent({ name: 'Message' }).exists()).toBe(false)
  })

  it('hands the empty field back once the error has swept out', async () => {
    vi.useFakeTimers()
    const wrapper = await submitWrongCredentials()

    await vi.advanceTimersByTimeAsync(3000)

    expect(wrapper.find('[role="alert"]').exists()).toBe(false)
    expect(passwordInput(wrapper).element.value).toBe('')
  })

  it('clears the error as soon as something is typed', async () => {
    const wrapper = await submitWrongCredentials()

    await passwordInput(wrapper).setValue('n')

    expect(wrapper.find('[role="alert"]').exists()).toBe(false)
  })

  it('names only the password under a remembered account', async () => {
    rememberUser({ username: 'alice', fullName: 'Alice Smith' })
    const wrapper = mountWithApp(LoginView)
    await flushPromises()
    await wrapper.find('[data-testid="login-chooser-sign-in"]').trigger('click')
    await flushPromises()

    await passwordInput(wrapper).setValue('wrong')
    await wrapper.find('form').trigger('submit.prevent')
    await flushPromises()

    expect(passwordInput(wrapper).element.value).toBe('')
    expect(wrapper.find('[role="alert"]').text()).toBe('Wrong password')
  })
})
