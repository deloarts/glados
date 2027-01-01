import { describe, it, expect, vi } from 'vitest'

vi.mock('@/features/auth/views/LoginView.vue', () => ({
  default: { name: 'LoginView', template: '<div />' },
}))

import router from '@/router'

// `/production/lots/:id` and `/production/lots/timeline` are both real
// destinations that differ only in the shape of the last segment. vue-router
// scores a static segment above a param one, so an unconstrained `:id` would
// out-rank `/production/lots/timeline` and swallow it, rendering the detail
// page with id="timeline".
// The `(\d+)` constraint in the route is what keeps them apart; these lock it.
//
// resolve() is used rather than push(): it exercises the matcher's ranking
// without running the auth guard, which is covered separately.
describe('lot detail route ranking', () => {
  it('matches a numeric id to the detail page', () => {
    const resolved = router.resolve('/production/lots/42')

    expect(resolved.name).toBe('LotDetail')
    expect(resolved.params.id).toBe('42')
  })

  it('leaves /production/lots/timeline to its own route', () => {
    const resolved = router.resolve('/production/lots/timeline')

    expect(resolved.name).toBe('ProductionLotsTimeline')
  })

  it('leaves the bare lots list to the production lots route', () => {
    const resolved = router.resolve('/production/lots')

    expect(resolved.name).toBe('ProductionLots')
  })

  it('sends a non-numeric id to the not found page', () => {
    // Unlike /procurement, the /production/:tab? route spans only one segment
    // past /production, so it does not reach this path.
    expect(router.resolve('/production/lots/abc').name).toBe('NotFound')
  })
})
