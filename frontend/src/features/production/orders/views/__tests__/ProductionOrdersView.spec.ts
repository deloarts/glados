import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { flushPromises, type VueWrapper } from '@vue/test-utils'
import { createMemoryHistory, createRouter, type Router } from 'vue-router'
import { defineComponent } from 'vue'

import { mountWithApp } from '@/test-utils/mountWithApp'

// Both modes are whole views of their own, so each is a named stub that
// renders its slot, which lets the board's mode button show.
vi.mock('../../../queue', () => ({
  ProductionQueueBoard: defineComponent({
    name: 'ProductionQueueBoard',
    template: '<div class="board-stub"><slot name="mode" /></div>',
  }),
}))
vi.mock('../ProductionOrdersListView.vue', () => ({
  default: defineComponent({ name: 'ProductionOrdersListView', template: '<div class="list-stub" />' }),
}))

import ProductionOrdersView from '../ProductionOrdersView.vue'

const STORAGE_KEY = 'glados.productionOrders.mode'

function makeRouter(): Router {
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/production/orders/board', name: 'ProductionOrdersBoard', component: ProductionOrdersView },
      { path: '/production/:tab?', name: 'Production', component: ProductionOrdersView },
    ],
  })
}

const mounted: VueWrapper[] = []

async function mountAt(path: string) {
  const router = makeRouter()
  await router.push(path)
  await router.isReady()
  const wrapper = mountWithApp(ProductionOrdersView, { global: { plugins: [router] } })
  mounted.push(wrapper)
  await flushPromises()
  return { wrapper, router }
}

describe('ProductionOrdersView', () => {
  beforeEach(() => localStorage.clear())
  afterEach(() => {
    for (const wrapper of mounted) wrapper.unmount()
    mounted.length = 0
  })

  it('opens on the list by default', async () => {
    const { wrapper } = await mountAt('/production/orders')

    expect(wrapper.find('.list-stub').exists()).toBe(true)
    expect(wrapper.find('.board-stub').exists()).toBe(false)
  })

  it('opens on the board when the board was picked last', async () => {
    localStorage.setItem(STORAGE_KEY, 'board')

    const { wrapper, router } = await mountAt('/production/orders')

    expect(router.currentRoute.value.path).toBe('/production/orders/board')
    expect(wrapper.find('.board-stub').exists()).toBe(true)
    expect(wrapper.find('.list-stub').exists()).toBe(false)
  })

  it('stays on the list for a link that brings a list filter', async () => {
    localStorage.setItem(STORAGE_KEY, 'board')

    const { wrapper, router } = await mountAt('/production/orders?inspections=1')

    expect(router.currentRoute.value.path).toBe('/production/orders')
    expect(wrapper.find('.list-stub').exists()).toBe(true)
  })

  it('goes back to the list from the board and remembers it', async () => {
    const { wrapper, router } = await mountAt('/production/orders/board')

    await wrapper.find('[data-testid="orders-board-list"]').trigger('click')
    await flushPromises()

    expect(router.currentRoute.value.path).toBe('/production/orders')
    expect(localStorage.getItem(STORAGE_KEY)).toBe('list')
    expect(wrapper.find('.list-stub').exists()).toBe(true)
  })
})
