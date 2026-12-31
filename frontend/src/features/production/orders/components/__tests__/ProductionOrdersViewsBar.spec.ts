import { describe, it, expect, beforeEach } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import { defineComponent } from 'vue'

import { mountWithApp } from '@/test-utils/mountWithApp'
import { i18n } from '@/core/i18n'
import ProductionOrdersViewsBar from '../ProductionOrdersViewsBar.vue'
import { useProductionOrdersFiltersStore } from '../../stores/productionOrdersFiltersStore'

import type { MenuItem } from 'openvue/menuitem'

async function mountBar(compact: boolean) {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/:p(.*)*', component: defineComponent({ template: '<div />' }) }],
  })
  await router.push('/production/orders')
  const wrapper = mountWithApp(ProductionOrdersViewsBar, {
    props: { compact },
    global: { plugins: [router] },
  })
  return { wrapper, router }
}

const label = (key: string) => i18n.global.t(`productionOrders.views.${key}`)

function run(items: MenuItem[], text: string): void {
  const item = items.find((i) => i.label === text)!
  ;(item.command as () => void)()
}

describe('ProductionOrdersViewsBar', () => {
  beforeEach(() => localStorage.clear())

  it('toggles each quick filter from its button on a full bar', async () => {
    const { wrapper } = await mountBar(false)
    const store = useProductionOrdersFiltersStore()

    await wrapper.find('[data-testid="orders-views-late-delivery"]').trigger('click')
    await wrapper.find('[data-testid="orders-views-late-committed"]').trigger('click')
    await wrapper.find('[data-testid="orders-views-hide-not-ready"]').trigger('click')
    await wrapper.find('[data-testid="orders-views-show-completed"]').trigger('click')
    await wrapper.find('[data-testid="orders-views-inspections-only"]').trigger('click')

    expect(store.lateDelivery).toBe(true)
    expect(store.lateCommitted).toBe(true)
    expect(store.hideNotReady).toBe(true)
    expect(store.inspectionsOnly).toBe(true)
    expect(store.showCompleted).toBe(true)
    expect(store.showCanceled).toBe(false)
  })

  it('puts the quick filters behind a split button that toggles and clears them', async () => {
    const { wrapper } = await mountBar(true)
    const store = useProductionOrdersFiltersStore()
    const split = wrapper
      .findAllComponents({ name: 'SplitButton' })
      .find((b) => b.attributes('data-testid') === 'orders-views-quick-filters')!

    run(split.props('model') as MenuItem[], label('lateCommitted'))
    run(split.props('model') as MenuItem[], label('showCanceled'))
    await wrapper.vm.$nextTick()
    expect(split.props('label')).toBe(i18n.global.t('productionOrders.views.quickFiltersCount', { n: 2 }))

    split.vm.$emit('click', new MouseEvent('click'))
    expect(store.lateCommitted).toBe(false)
    expect(store.showCanceled).toBe(false)
  })

  it('names the active grouping on the Group By button', async () => {
    const { wrapper } = await mountBar(false)
    const store = useProductionOrdersFiltersStore()

    store.setGroupBy('week')
    await wrapper.vm.$nextTick()

    const viewsBar = wrapper.findComponent({ name: 'ViewsBar' })
    expect(viewsBar.props('groupByLabel')).toBe(
      i18n.global.t('productionOrders.views.groupByActive', { group: label('groupByItems.week') }),
    )
  })

  it('opens the board and remembers it', async () => {
    const { wrapper, router } = await mountBar(false)

    await wrapper.find('[data-testid="orders-views-board"]').trigger('click')
    await flushPromises()

    expect(router.currentRoute.value.path).toBe('/production/orders/board')
    expect(localStorage.getItem('glados.productionOrders.mode')).toBe('board')
  })
})
