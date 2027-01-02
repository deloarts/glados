import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'

import { mountWithApp } from '@/test-utils/mountWithApp'
import { makeProductionOrderResponse } from '@/test-utils/factories'

import type { ProductionOrderCostResponse } from '../../types/productionCosts'

const getProductionOrderCost = vi.hoisted(() =>
  vi.fn<(id: number) => Promise<ProductionOrderCostResponse>>(),
)
vi.mock('../../api/getProductionOrderCost', () => ({ getProductionOrderCost }))

import OrderCostPanel from '../OrderCostPanel.vue'

type Cost = NonNullable<ProductionOrderCostResponse['cost']>

function makeCost(overrides: Partial<Cost> = {}): Cost {
  return {
    is_actual: true,
    split_estimated: false,
    setup: { minutes: 30, machine: 3100, labour: 2400 },
    attended: { minutes: 90, machine: 9300, labour: 7200 },
    unattended: { minutes: 0, machine: 0, labour: 0 },
    machine: 12400,
    labour: 9600,
    total: 22000,
    machine_hourly: 6200,
    machine_rate_from: '2026-01-01',
    labour_hourly: 4800,
    labour_rate_from: '2026-02-01',
    persons: 1,
    tending_load: 50,
    ...overrides,
  }
}

async function mountPanel(
  answer: Partial<ProductionOrderCostResponse>,
  status: 'completed' | 'queued' | 'canceled' = 'completed',
) {
  getProductionOrderCost.mockResolvedValue({
    production_order_id: 1,
    cost: null,
    gaps: [],
    ...answer,
  })
  const wrapper = mountWithApp(OrderCostPanel, {
    props: { order: makeProductionOrderResponse({ status }) },
  })
  await flushPromises()
  return wrapper
}

describe('OrderCostPanel', () => {
  beforeEach(() => {
    getProductionOrderCost.mockReset()
  })

  it('shows the cost by kind of work with its rates and leaves out work nobody did', async () => {
    const wrapper = await mountPanel({ cost: makeCost() })

    expect(wrapper.findAll('tbody tr')).toHaveLength(2)
    expect(wrapper.get('[data-testid="order-cost-total"]').text()).toBe('€220.00')
    expect(wrapper.text()).toContain('2:00 h')
    expect(wrapper.text()).toContain('€62.00 per hour')
    expect(wrapper.text()).toContain('€48.00 per hour')
    expect(wrapper.text()).not.toContain('Expected')
  })

  it('names no machine rate for work without a machine', async () => {
    const wrapper = await mountPanel({ cost: makeCost({ machine_hourly: null }) })

    expect(wrapper.text()).not.toContain('Machine €')
  })

  it('marks the cost of an open order as expected', async () => {
    const wrapper = await mountPanel({ cost: makeCost({ is_actual: false }) }, 'queued')

    expect(wrapper.text()).toContain('Expected Costs')
    expect(wrapper.text()).toContain('the rates of today')
  })

  it('says what is missing, or that the cost is on its way, instead of a zero', async () => {
    const missing = await mountPanel({ gaps: ['machine_rate', 'labour_rate'] })
    expect(missing.get('[data-testid="order-cost-gaps"]').findAll('p')).toHaveLength(2)
    expect(missing.text()).not.toContain('€')

    const unplanned = await mountPanel({ gaps: ['time'] }, 'queued')
    expect(unplanned.text()).toContain('no planned time yet')

    const waiting = await mountPanel({})
    expect(waiting.text()).toContain('within a few minutes')
  })

  it('stays away for a canceled order', async () => {
    const wrapper = await mountPanel({}, 'canceled')

    expect(wrapper.find('[data-testid="order-cost"]').exists()).toBe(false)
  })

  it('reads the cost again when the order was loaded anew', async () => {
    const wrapper = await mountPanel({}, 'queued')
    await wrapper.setProps({ order: makeProductionOrderResponse({ status: 'completed' }) })
    await flushPromises()

    expect(getProductionOrderCost).toHaveBeenCalledTimes(2)
  })
})
