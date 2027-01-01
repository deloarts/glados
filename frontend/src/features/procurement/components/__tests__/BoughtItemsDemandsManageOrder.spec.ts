import { describe, it, expect, vi, beforeEach } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

import { mountWithApp } from '@/test-utils/mountWithApp'
import { makeDemandItemResponse, makeOrderResponse } from '@/test-utils/factories'
import { useBoughtItemsProcurementStore } from '../../stores/boughtItemsProcurementStore'

const postMock = vi.fn<(url: string, body: unknown) => Promise<unknown>>()
vi.mock('@/core/api', () => ({
  default: {
    get: vi.fn<() => Promise<unknown>>().mockResolvedValue({
      data: { items: [], total: 0, limit: 0, skip: 0 },
    }),
    post: (url: string, body: unknown) => postMock(url, body),
  },
}))

import BoughtItemsDemandsManageOrder from '../BoughtItemsDemandsManageOrder.vue'

async function mountPanel() {
  const pinia = createPinia()
  setActivePinia(pinia)
  const wrapper = mountWithApp(BoughtItemsDemandsManageOrder, {
    pinia,
    global: { stubs: { RouterLink: true } },
  })
  const store = useBoughtItemsProcurementStore()
  store.selectedDemands = [1, 2, 3].map((id) =>
    makeDemandItemResponse({ id, item_id: id, item_article_name: `Bolt ${id}`, quantity: 5 }),
  )
  await flushPromises()
  wrapper
    .get('.order-select-row')
    .findComponent({ name: 'Select' })
    .vm.$emit('update:modelValue', makeOrderResponse({ id: 10, order_number: 'ORD-10' }))
  await flushPromises()
  return { wrapper, store }
}

const refused = {
  response: { data: { detail: 'Demand #2 is covered.' } },
  isAxiosError: true,
}

describe('BoughtItemsDemandsManageOrder', () => {
  beforeEach(() => {
    postMock.mockReset().mockResolvedValue({ data: { id: 100 } })
  })

  it('keeps the failed and the untried rows, drops the saved one and names the failure', async () => {
    const { wrapper, store } = await mountPanel()
    postMock.mockResolvedValueOnce({ data: { id: 100 } }).mockRejectedValueOnce(refused)

    await wrapper.get('.panel-footer button').trigger('click')
    await flushPromises()

    expect(store.selectedDemands.map((d) => d.id)).toEqual([2, 3])
    expect(wrapper.findAll('.row-card')).toHaveLength(2)
    expect(wrapper.text()).toContain('1 line added, Bolt 2 failed: Demand #2 is covered.')
  })

  it('adds only the rows that were left on the retry', async () => {
    const { wrapper, store } = await mountPanel()
    postMock.mockResolvedValueOnce({ data: { id: 100 } }).mockRejectedValueOnce(refused)
    await wrapper.get('.panel-footer button').trigger('click')
    await flushPromises()
    postMock.mockClear()

    await wrapper.get('.panel-footer button').trigger('click')
    await flushPromises()

    const items = postMock.mock.calls
      .filter(([url]) => url === '/orders/10/items')
      .map(([, body]) => (body as { bought_item_id: number }).bought_item_id)
    expect(items).toEqual([2, 3])
    expect(store.selectedDemands).toEqual([])
  })
})
