import { describe, it, expect, vi, afterEach } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createRouter, createMemoryHistory } from 'vue-router'
import Tooltip from 'openvue/tooltip'

import { mountWithApp } from '@/test-utils/mountWithApp'
import { userWithPermissions } from '@/test-utils/factories'
import { i18n } from '@/core/i18n'
import { useCurrentUserStore } from '@/core/stores/currentUserStore'

import ProductionCapacityControls from '../ProductionCapacityControls.vue'

const router = createRouter({
  history: createMemoryHistory(),
  routes: [
    { path: '/', name: 'Home', component: { template: '<div />' } },
    // The Production tab view owns this path through its /production/:tab?
    // catch-all; this stands in to give HelpButton a route path to resolve.
    {
      path: '/production/capacity',
      name: 'ProductionCapacity',
      component: { template: '<div />' },
    },
    { path: '/handbook/:section/:page', name: 'HandbookPage', component: { template: '<div />' } },
  ],
})

afterEach(() => {
  document.body.innerHTML = ''
})

describe('ProductionCapacityControls', () => {
  it('carries no planning actions; those sit on the planning board', async () => {
    await router.push('/production/capacity')
    await router.isReady()
    const pinia = createPinia()
    setActivePinia(pinia)
    useCurrentUserStore().user = userWithPermissions(['write:production_orders'])

    const wrapper = mountWithApp(ProductionCapacityControls, {
      pinia,
      props: { dateRange: [new Date('2026-08-24'), new Date('2026-08-28')] },
      global: { plugins: [router], directives: { tooltip: Tooltip } },
      attachTo: document.body,
    })
    await flushPromises()

    expect(document.querySelector('[data-testid="extend-commitment"]')).toBeNull()
    expect(
      document.querySelector(`[aria-label="${i18n.global.t('productionSchedule.autoPlan.trigger')}"]`),
    ).toBeNull()

    wrapper.unmount()
    await router.push('/')
  })

  // HelpButton has no slug, so the route path alone resolves the Capacity
  // page, as on the real tab.
  it('shows a handbook button that opens the Capacity doc, resolved from the route path alone', async () => {
    await router.push('/production/capacity')
    await router.isReady()

    const pinia = createPinia()
    setActivePinia(pinia)
    useCurrentUserStore().user = userWithPermissions(['write:production_orders'])

    const wrapper = mountWithApp(ProductionCapacityControls, {
      pinia,
      props: { dateRange: [new Date('2026-08-24'), new Date('2026-08-28')] },
      global: { plugins: [router], directives: { tooltip: Tooltip } },
      attachTo: document.body,
    })
    await flushPromises()

    const handbookButton = document.querySelector(
      `[aria-label="${i18n.global.t('handbook.tooltip')}"]`,
    ) as HTMLButtonElement | null
    expect(handbookButton).not.toBeNull()

    handbookButton!.click()
    await flushPromises()
    await vi.waitFor(() => {
      expect(document.querySelector('.handbook-prose')).not.toBeNull()
    })
    expect(document.body.textContent).toContain('Why is a slot free?')

    wrapper.unmount()
    await router.push('/')
  })
})
