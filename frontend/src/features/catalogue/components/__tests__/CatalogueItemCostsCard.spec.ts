import { describe, expect, it } from 'vitest'

import { makeMadeItemResponse } from '@/test-utils/factories'
import { mountWithApp } from '@/test-utils/mountWithApp'
import CatalogueItemCostsCard from '../CatalogueItemCostsCard.vue'

import type { MadeItemCostResponse, MadeItemLotCostResponse } from '@/features/production'

function lot(overrides: Partial<MadeItemLotCostResponse> = {}): MadeItemLotCostResponse {
  return {
    lot_id: 7,
    lot_number: 'L-7',
    status: 'completed',
    project_id: 1,
    project_number: 'P-1',
    quantity: 4,
    completed_at: '2026-05-01T08:00:00Z',
    purchases: [],
    material: 4000,
    external_work: 1000,
    machine: 2000,
    labour: 1000,
    total: 8000,
    missing: 0,
    uncosted_orders: 0,
    estimated: false,
    good_pieces: 4,
    per_piece: 2000,
    ...overrides,
  }
}

function cost(
  finished: Partial<MadeItemCostResponse['finished']> = {},
  engineering: Partial<MadeItemCostResponse['engineering']> = {},
  lots = [lot()],
): MadeItemCostResponse {
  return {
    made_item_id: 1,
    finished: {
      lots: 1,
      good_pieces: 4,
      material: 4000,
      external_work: 1000,
      machine: 2000,
      labour: 1000,
      total: 8000,
      per_piece: 2000,
      missing: 0,
      uncosted_orders: 0,
      estimated: false,
      ...finished,
    },
    engineering: { minutes: 90, amount: 12000, uncosted_minutes: 0, per_piece: 3000, ...engineering },
    lots,
  }
}

const ExpectedStub = {
  name: 'ExpectedItemCosts',
  props: ['itemId', 'startQuantity', 'refreshOn'],
  template: '<div data-testid="expected-stub" />',
}

function mountCard(value: MadeItemCostResponse | null, error = false) {
  return mountWithApp(CatalogueItemCostsCard, {
    props: { item: makeMadeItemResponse({ id: 1 }), cost: value, loading: false, error },
    global: { stubs: { ExpectedItemCosts: ExpectedStub } },
  })
}

describe('CatalogueItemCostsCard', () => {
  it('shows the cost per good piece by kind, with engineering apart from it', () => {
    const wrapper = mountCard(cost())
    expect(wrapper.find('[data-testid="cost-per-piece"]').text()).toContain('20.00')
    const rows = wrapper.findAll('[data-testid="cost-breakdown"] tr').map((row) => row.text())
    expect(rows[1]).toContain('10.00')
    expect(rows.at(-1)).toContain('80.00')
    expect(wrapper.find('[data-testid="cost-engineering"]').text()).toContain('120.00')
    expect(wrapper.text()).toContain('1:30 h')
    expect(wrapper.text()).toContain('30.00')
    expect(wrapper.find('[data-testid="cost-notes"]').exists()).toBe(false)
  })

  it('names what has no cost instead of passing the sum off as complete', () => {
    const notes = mountCard(
      cost({ missing: 2, uncosted_orders: 1 }, { uncosted_minutes: 60 }),
    ).find('[data-testid="cost-notes"]')
    expect(notes.text()).toContain('2 purchased parts have no price')
    expect(notes.text()).toContain('One completed production order has no cost')
    expect(notes.text()).toContain('1:00 h of engineering')
  })

  it('shows a dash, not zero, for a kind whose cost nobody knows yet', () => {
    const unknown = { machine: 0, labour: 0, total: 5000, uncosted_orders: 1 }
    const wrapper = mountCard(cost(unknown, { amount: 0, uncosted_minutes: 90 }, [lot(unknown)]))
    const rows = wrapper.findAll('[data-testid="cost-breakdown"] tr').map((row) => row.text())
    expect(rows[3]).toBe('Machine--')
    expect(rows[1]).toContain('40.00')
    expect(wrapper.find('[data-testid="cost-engineering"]').text()).toBe('-')
  })

  it('shows no cost per piece and no breakdown while no lot is finished', () => {
    const wrapper = mountCard(
      cost({ lots: 0, good_pieces: 0, per_piece: null }, { per_piece: null }, [
        lot({ status: 'in_progress', good_pieces: 0, per_piece: null }),
      ]),
    )
    expect(wrapper.text()).toContain('No lot is finished yet.')
    expect(wrapper.find('[data-testid="cost-breakdown"]').exists()).toBe(false)
    expect(wrapper.text()).toContain('L-7')
  })

  it('switches to the expected costs, starting with the quantity of the newest lot', async () => {
    const wrapper = mountCard(cost({}, {}, [lot({ quantity: 12 }), lot({ quantity: 4 })]))
    expect(wrapper.find('[data-testid="expected-stub"]').exists()).toBe(false)
    await wrapper.findAll('[data-testid="cost-view"] button')[1]!.trigger('click')
    const expected = wrapper.findComponent({ name: 'ExpectedItemCosts' })
    expect(expected.props()).toMatchObject({ itemId: 1, startQuantity: 12 })
    expect(wrapper.find('[data-testid="cost-per-piece"]').exists()).toBe(false)
  })

  it('opens the lot of a clicked row', async () => {
    const wrapper = mountCard(cost())
    await wrapper.find('.lots tbody tr').trigger('click')
    expect(wrapper.emitted('open-lot')).toEqual([[7]])
  })

  it('shows the section error', () => {
    expect(mountCard(null, true).text()).toContain('Could not load this section.')
  })
})
