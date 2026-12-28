import { describe, it, expect } from 'vitest'

import { mountWithApp } from '@/test-utils/mountWithApp'
import { makeProductionOrderResponse } from '@/test-utils/factories/productionOrder'
import ProductionOrderActionsCell from '../ProductionOrderActionsCell.vue'

import type { ProductionOrderResponse } from '../../../types/productionOrdersResponse'

function mountCell(order: ProductionOrderResponse, rights = { canWrite: true, canManage: true }) {
  return mountWithApp(ProductionOrderActionsCell, { props: { order, lot: null, ...rights } })
}

describe('ProductionOrderActionsCell', () => {
  it('starts a ready queued order', async () => {
    const order = makeProductionOrderResponse({ can_start: true, machine_id: 1 })
    const wrapper = mountCell(order)

    await wrapper.find('[data-testid="order-row-start"]').trigger('click')

    expect(wrapper.emitted('start')?.[0]?.[0]).toMatchObject({ id: order.id })
  })

  it('disables Start while the backend would refuse it', () => {
    const wrapper = mountCell(makeProductionOrderResponse({ can_start: false, machine_id: 1 }))

    expect(wrapper.find('[data-testid="order-row-start"]').attributes('disabled')).toBeDefined()
  })

  it('keeps the actions visible but disabled without the rights', () => {
    const wrapper = mountCell(makeProductionOrderResponse({ can_start: true, machine_id: 1 }), {
      canWrite: false,
      canManage: false,
    })

    expect(wrapper.find('[data-testid="order-row-start"]').attributes('disabled')).toBeDefined()
    expect(wrapper.find('[data-testid="order-row-pin"]').attributes('disabled')).toBeDefined()
    expect(wrapper.find('[data-testid="order-row-more"]').attributes('disabled')).toBeDefined()
  })

  it('offers nothing on a finished order', () => {
    const wrapper = mountCell(makeProductionOrderResponse({ status: 'completed' }))

    expect(wrapper.find('.row-actions').exists()).toBe(false)
  })
})
