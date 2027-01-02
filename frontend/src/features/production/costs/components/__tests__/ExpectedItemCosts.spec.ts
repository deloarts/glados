import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'

import { mountWithApp } from '@/test-utils/mountWithApp'

import type { ExpectedMadeItemCostResponse, ExpectedRunResponse } from '../../types/productionCosts'

const getExpectedMadeItemCost = vi.hoisted(() =>
  vi.fn<(id: number, quantity: number) => Promise<ExpectedMadeItemCostResponse>>(),
)
vi.mock('../../api/getExpectedMadeItemCost', () => ({ getExpectedMadeItemCost }))

import ExpectedItemCosts from '../ExpectedItemCosts.vue'

function makeRun(overrides: Partial<ExpectedRunResponse> = {}): ExpectedRunResponse {
  return {
    steps: [{ enGB: 'Milling' }],
    external: false,
    machine_id: 3,
    machine_name: 'DMU 50',
    setup_minutes: 30,
    processing_minutes: 200,
    machine: 23000,
    labour: 19167,
    external_work: null,
    gaps: [],
    ...overrides,
  }
}

function makeCost(
  overrides: Partial<ExpectedMadeItemCostResponse> = {},
): ExpectedMadeItemCostResponse {
  return {
    made_item_id: 1,
    quantity: 10,
    runs: [makeRun()],
    purchase: {
      kind: 'material',
      basis: 'last_price',
      name: 'Round bar 40',
      quantity: 10,
      unit: 'pcs',
      amount: 23000,
      order_id: null,
      order_item_id: null,
    },
    material: 23000,
    external_work: 0,
    machine: 23000,
    labour: 19167,
    total: 65167,
    per_piece: 6517,
    missing: 0,
    ...overrides,
  }
}

async function mountCosts(answer = makeCost()) {
  getExpectedMadeItemCost.mockResolvedValue(answer)
  const wrapper = mountWithApp(ExpectedItemCosts, { props: { itemId: 1, startQuantity: 10 } })
  await flushPromises()
  return wrapper
}

describe('ExpectedItemCosts', () => {
  beforeEach(() => {
    getExpectedMadeItemCost.mockReset()
  })

  it('shows every run with its machine, the material, the sum and the cost per piece', async () => {
    const wrapper = await mountCosts()
    expect(getExpectedMadeItemCost).toHaveBeenCalledWith(1, 10)
    const rows = wrapper.findAll('[data-testid="expected-table"] tbody tr').map((r) => r.text())
    expect(rows[0]).toContain('Milling')
    expect(rows[0]).toContain('DMU 50')
    expect(rows[0]).toContain('0:30 h')
    expect(rows[0]).toContain('421.67')
    expect(rows[1]).toContain('Round bar 40')
    expect(wrapper.find('[data-testid="expected-total"]').text()).toContain('651.67')
    expect(wrapper.find('[data-testid="expected-per-piece"]').text()).toContain('65.17')
    expect(wrapper.find('[data-testid="expected-notes"]').exists()).toBe(false)
  })

  it('asks again for another quantity and keeps the last answer while the field is empty', async () => {
    const wrapper = await mountCosts()
    const field = wrapper.findComponent('[data-testid="expected-quantity"]')
    ;(field as unknown as { vm: { $emit: (name: string, value: unknown) => void } }).vm.$emit(
      'update:modelValue',
      null,
    )
    await flushPromises()
    expect(getExpectedMadeItemCost).toHaveBeenCalledTimes(1)
    expect(wrapper.find('[data-testid="expected-total"]').exists()).toBe(true)
    ;(field as unknown as { vm: { $emit: (name: string, value: unknown) => void } }).vm.$emit(
      'update:modelValue',
      50,
    )
    await flushPromises()
    expect(getExpectedMadeItemCost).toHaveBeenLastCalledWith(1, 50)
  })

  it('names what has no cost and never shows it as zero', async () => {
    const wrapper = await mountCosts(
      makeCost({
        runs: [
          makeRun({
            machine: null,
            labour: null,
            setup_minutes: null,
            processing_minutes: null,
            gaps: ['machine_rate'],
          }),
          makeRun({
            steps: [{ enGB: 'Hardening' }],
            external: true,
            machine_id: null,
            machine_name: null,
            setup_minutes: null,
            processing_minutes: null,
            machine: null,
            labour: null,
          }),
        ],
        missing: 2,
      }),
    )
    const notes = wrapper.find('[data-testid="expected-notes"]').text()
    expect(notes).toContain('Milling: DMU 50 has no hourly rate today.')
    expect(notes).toContain('Hardening: never bought at a price.')
    const rows = wrapper.findAll('[data-testid="expected-table"] tbody tr').map((r) => r.text())
    expect(rows[1]).toBe('HardeningSupplier-')
  })

  it('says that an item without a work plan cannot be estimated', async () => {
    const wrapper = await mountCosts(makeCost({ runs: [] }))
    expect(wrapper.text()).toContain('The item has no work plan yet')
    expect(wrapper.find('[data-testid="expected-table"]').exists()).toBe(false)
  })
})
