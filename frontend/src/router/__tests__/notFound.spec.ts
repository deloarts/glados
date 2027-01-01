import { describe, expect, it, vi } from 'vitest'

import { mountWithApp } from '@/test-utils/mountWithApp'

vi.mock('@/features/auth/views/LoginView.vue', () => ({
  default: { name: 'LoginView', template: '<div />' },
}))

import NotFoundView from '@/app/views/NotFoundView.vue'
import router from '@/router'

describe('router - unknown addresses', () => {
  it.each(['/no-such-page', '/production/lots/abc/def/ghi'])('%s lands on the not found page', (path) => {
    expect(router.resolve(path).name).toBe('NotFound')
  })

  it.each(['/dashboard', '/settings', '/login'])('%s keeps its own page', (path) => {
    expect(router.resolve(path).name).not.toBe('NotFound')
  })

  it('names the address and offers the way to the start page', () => {
    const wrapper = mountWithApp(NotFoundView, {
      global: {
        mocks: { $route: { path: '/no-such-page' } },
        plugins: [router],
      },
    })

    expect(wrapper.get('[data-testid="not-found"]').text()).toContain('does not exist')
    expect(wrapper.get('a').attributes('href')).toBe('/')
    wrapper.unmount()
  })
})
