import { describe, it, expect } from 'vitest'

import { mountWithApp } from '@/test-utils/mountWithApp'
import { makeProductionOrderResponse } from '@/test-utils/factories/productionOrder'
import ProductionOrderStateCell from '../ProductionOrderStateCell.vue'
import { orderCellWarnings } from '../../utils/productionOrderCellWarnings'

import type { ProductionOrderResponse } from '../../../types/productionOrdersResponse'

function mountCell(order: ProductionOrderResponse) {
  return mountWithApp(ProductionOrderStateCell, {
    props: { order, warnings: orderCellWarnings(order, 'state', false) },
  })
}

describe('ProductionOrderStateCell', () => {
  it('shows Not Ready as a tag and keeps the reasons out of the cell', () => {
    const wrapper = mountCell(
      makeProductionOrderResponse({ ready_to_start: false, waiting_on_raw_material: true }),
    )

    expect(wrapper.find('[data-testid="order-row-state"]').text()).toContain('Not Ready')
    expect(wrapper.text()).not.toContain('Waiting on raw material')
  })

  it('names no reasons on a Ready tag, since they do not block Start', () => {
    const wrapper = mountCell(
      makeProductionOrderResponse({ ready_to_start: true, lot_released: false }),
    )

    expect(wrapper.find('[data-testid="order-row-state"]').text()).toBe('Ready')
    expect(wrapper.find('[data-testid="order-row-state"]').attributes('data-pd-tooltip')).toBeUndefined()
  })

  it('shows Running for a running order', () => {
    const wrapper = mountCell(makeProductionOrderResponse({ status: 'in_progress' }))

    expect(wrapper.find('[data-testid="order-row-state"]').text()).toBe('Running')
  })

  it('shows Paused for a paused order, whatever readiness is stored', () => {
    const wrapper = mountCell(
      makeProductionOrderResponse({ status: 'paused', ready_to_start: false }),
    )

    expect(wrapper.find('[data-testid="order-row-state"]').text()).toBe('Paused')
    expect(wrapper.text()).not.toContain('Not Ready')
  })

  it('shows no state for a finished order', () => {
    const wrapper = mountCell(makeProductionOrderResponse({ status: 'completed' }))

    expect(wrapper.find('[data-testid="order-row-state"]').exists()).toBe(false)
  })
})
