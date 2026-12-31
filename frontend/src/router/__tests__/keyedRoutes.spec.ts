import { describe, expect, it, vi } from 'vitest'

vi.mock('@/features/auth/views/LoginView.vue', () => ({
  default: { name: 'LoginView', template: '<div />' },
}))

import router from '@/router'

// These views read their id once, while they are set up, so the layout has to
// mount them anew when a scan or a link leads to another record.
describe('pages that start afresh for another record', () => {
  it.each(['ProjectDetail', 'OrderDetail', 'QuoteRequestDetail', 'LotDetail'])('%s is keyed by its id', (name) => {
    expect(router.getRoutes().find((route) => route.name === name)?.meta.keyBy).toBe('id')
  })
})
