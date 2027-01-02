import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'

import { mountWithApp } from '@/test-utils/mountWithApp'
import { RouteStub, makeLotResponse, makeTestRouter } from '@/test-utils/factories'

import type { LotCostResponse } from '../../../../costs/types/productionCosts'

const getLotCost = vi.hoisted(() => vi.fn<(id: number) => Promise<LotCostResponse>>())
vi.mock('../../../../costs/api/getLotCost', () => ({ getLotCost }))

import LotRecordCosts from '../LotRecordCosts.vue'

function makeCost(overrides: Partial<LotCostResponse> = {}): LotCostResponse {
  return {
    lot_id: 1,
    lot_number: 'L-1',
    purchases: [],
    material: 10000,
    external_work: 0,
    machine: 6200,
    labour: 4800,
    total: 21000,
    missing: 0,
    uncosted_orders: 0,
    estimated: false,
    good_pieces: 0,
    per_piece: null,
    open: { orders: 0, machine: 0, labour: 0, total: 0, unknown_orders: 0 },
    ...overrides,
  }
}

async function mountCosts(cost: LotCostResponse) {
  getLotCost.mockResolvedValue(cost)
  const wrapper = mountWithApp(LotRecordCosts, {
    props: { lot: makeLotResponse() },
    global: {
      plugins: [makeTestRouter([{ path: '/procurement/orders/:id', component: RouteStub }])],
    },
  })
  await flushPromises()
  return wrapper
}

const cells = (wrapper: Awaited<ReturnType<typeof mountCosts>>) =>
  wrapper.findAll('.cost-table tbody tr').map((row) => row.findAll('td').map((td) => td.text()))

describe('LotRecordCosts', () => {
  beforeEach(() => {
    getLotCost.mockReset()
  })

  it('shows a finished lot with its cost per good piece and nothing expected', async () => {
    const wrapper = await mountCosts(makeCost({ good_pieces: 4, per_piece: 5250 }))

    expect(wrapper.get('[data-testid="lot-cost-total"]').text()).toBe('€210.00')
    expect(wrapper.get('[data-testid="lot-cost-per-piece"]').text()).toContain('€52.50')
    expect(wrapper.find('[data-testid="lot-cost-expected"]').exists()).toBe(false)
    expect(wrapper.find('[data-testid="lot-cost-notes"]').exists()).toBe(false)
  })

  it('keeps what open orders are expected to cost apart from the cost so far', async () => {
    const wrapper = await mountCosts(
      makeCost({ open: { orders: 2, machine: 3100, labour: 2400, total: 5500, unknown_orders: 0 } }),
    )

    expect(wrapper.get('[data-testid="lot-cost-total"]').text()).toBe('€210.00')
    expect(wrapper.get('[data-testid="lot-cost-expected"]').text()).toBe('€55.00')
  })

  it('counts only the open orders the expected sum is made of', async () => {
    const wrapper = await mountCosts(
      makeCost({ open: { orders: 2, machine: 3100, labour: 2400, total: 5500, unknown_orders: 1 } }),
    )
    expect(wrapper.text()).toContain('what one open production order costs')

    const unknown = await mountCosts(
      makeCost({ open: { orders: 1, machine: 0, labour: 0, total: 0, unknown_orders: 1 } }),
    )
    expect(unknown.get('[data-testid="lot-cost-expected"]').text()).not.toContain('€')
  })

  it('shows a cost nobody knows as a dash and says why', async () => {
    const wrapper = await mountCosts(
      makeCost({
        machine: 0,
        labour: 0,
        uncosted_orders: 1,
        missing: 1,
        purchases: [
          {
            kind: 'external_work',
            basis: 'no_price',
            name: 'Hardening',
            quantity: 4,
            unit: 'pcs',
            amount: null,
            order_id: 9,
            order_item_id: 12,
          },
        ],
      }),
    )

    const [, external, machine, labour] = cells(wrapper)
    for (const row of [external, machine, labour]) expect(row![0]).not.toContain('€')
    expect(wrapper.get('[data-testid="lot-cost-notes"]').text()).toContain('no price')
    expect(wrapper.get('a').attributes('href')).toBe('/procurement/orders/9')
  })

  it('says so when it could not be loaded', async () => {
    getLotCost.mockRejectedValue(new Error('offline'))
    const wrapper = mountWithApp(LotRecordCosts, { props: { lot: makeLotResponse() } })
    await flushPromises()

    expect(wrapper.get('.empty-note').text()).toBe('This could not be loaded. Reload the page.')
  })
})
