import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ConfirmationService from 'openvue/confirmationservice'

import { mountWithApp } from '@/test-utils/mountWithApp'
import { userWithPermissions } from '@/test-utils/factories'
import { useCurrentUserStore } from '@/core/stores/currentUserStore'
import { Permission } from '@/core/auth/permissions'
import type { CostRateResponse, CurrentCostRatesResponse } from '../../types/costRateResponse'

// The created cells load the user list for the creator's card.
vi.mock('@/core/api/users/getUserDirectory', () => ({
  getUserDirectory: async () => ({ items: [], total: 0, limit: 0, skip: 0 }),
}))

const api = vi.hoisted(() => ({
  getCostRates: vi.fn(),
  getCurrentCostRates: vi.fn(),
  createCostRate: vi.fn(),
  updateCostRate: vi.fn(),
  deleteCostRate: vi.fn(),
}))
vi.mock('../../api/costRates', () => api)

import CostRatesDialog from '../CostRatesDialog.vue'

function rate(id: number, validFrom: string, amount: number): CostRateResponse {
  return {
    id,
    public_id: `rate-${id}`,
    created: '2026-01-01T08:00:00Z',
    changed: null,
    kind: 'machine',
    machine_id: 1,
    valid_from: validFrom,
    amount,
    note: null,
    creator_id: 1,
    creator_full_name: 'Ada',
    changed_by_id: null,
    changed_by_full_name: null,
    changes: [],
    in_use: false,
  }
}

const CURRENT: CurrentCostRatesResponse = {
  day: '2026-06-01',
  production_labour: 5000,
  engineering_labour: null,
  machines: [{ machine_id: 1, without_staff: 4200, with_staff: 6700, valid_from: '2026-01-01' }],
}

async function mountDialog(
  machine: { id: number; internal_name: string } | null,
  permissions: string[] = [Permission.READ_COSTS, Permission.WRITE_COSTS],
) {
  const pinia = createPinia()
  setActivePinia(pinia)
  useCurrentUserStore().user = userWithPermissions(permissions)
  const wrapper = mountWithApp(CostRatesDialog, {
    pinia,
    attachTo: document.body,
    global: { plugins: [ConfirmationService] },
    props: { machine, visible: false },
  })
  await wrapper.setProps({ visible: true })
  await flushPromises()
  return wrapper
}

const MILL = { id: 1, internal_name: 'MILL-1' }

function button(selector: string): HTMLButtonElement {
  return document.body.querySelector<HTMLButtonElement>(selector)!
}

beforeEach(() => {
  api.getCostRates.mockResolvedValue([rate(2, '2099-01-01', 9900), rate(1, '2026-01-01', 4200)])
  api.getCurrentCostRates.mockResolvedValue(CURRENT)
  api.updateCostRate.mockResolvedValue(rate(1, '2026-01-01', 4200))
})

afterEach(() => {
  document.body.innerHTML = ''
  vi.clearAllMocks()
})

describe('CostRatesDialog', () => {
  it('shows what the machine costs now and marks the rate in force, not a future one', async () => {
    const wrapper = await mountDialog(MILL)

    expect(api.getCostRates).toHaveBeenCalledWith('machine', 1)
    const now = document.body.querySelector('[data-testid="cost-rates-now"]')!.textContent
    expect(now).toContain('42')
    expect(now).toContain('67')
    const rows = [...document.body.querySelectorAll('tbody tr')]
    expect(rows[0]!.querySelector('[data-testid="cost-rate-active"]')).toBeNull()
    expect(rows[1]!.querySelector('[data-testid="cost-rate-active"]')).not.toBeNull()
    wrapper.unmount()
  })

  it('corrects a rate with the amount in cents', async () => {
    const wrapper = await mountDialog(MILL)
    const edit = document.body.querySelectorAll('tbody tr')[1]!.querySelector('button')!
    edit.click()
    await flushPromises()
    button('[data-testid="cost-rate-save"]').click()
    await flushPromises()

    expect(api.updateCostRate).toHaveBeenCalledWith(1, {
      valid_from: '2026-01-01',
      amount: 4200,
      note: null,
    })
    expect(api.createCostRate).not.toHaveBeenCalled()
    expect(wrapper.emitted('changed')).toHaveLength(1)
    wrapper.unmount()
  })

  it('sends nothing while the amount is missing', async () => {
    const wrapper = await mountDialog(MILL)
    button('[data-testid="cost-rate-save"]').click()
    await flushPromises()

    expect(api.createCostRate).not.toHaveBeenCalled()
    expect(document.body.querySelector('[data-testid="cost-rate-error"]')).not.toBeNull()
    wrapper.unmount()
  })

  it('shows the labour rates of production without a machine', async () => {
    const wrapper = await mountDialog(null)

    expect(api.getCostRates).toHaveBeenCalledWith('production_labour', null)
    expect(document.body.querySelector('[data-testid="cost-rates-now"]')).toBeNull()
    wrapper.unmount()
  })

  it('leaves only the note to change on a rate finished work was costed with', async () => {
    api.getCostRates.mockResolvedValue([{ ...rate(1, '2026-01-01', 4200), in_use: true }])
    const wrapper = await mountDialog(MILL)

    const [edit, remove] = document.body.querySelectorAll<HTMLButtonElement>('.row-actions button')
    expect(remove!.disabled).toBe(true)
    edit!.click()
    await flushPromises()

    const inputs = [...document.body.querySelectorAll<HTMLInputElement>('.rate-form input')]
    expect(inputs.map((input) => input.disabled)).toEqual([true, true, false])
    expect(document.body.querySelector('[data-testid="cost-rate-in-use"]')).not.toBeNull()
    wrapper.unmount()
  })

  it('locks every change without write:costs', async () => {
    const wrapper = await mountDialog(MILL, [Permission.READ_COSTS])

    expect(button('[data-testid="cost-rate-save"]').disabled).toBe(true)
    const rowButtons = [...document.body.querySelectorAll<HTMLButtonElement>('.row-actions button')]
    expect(rowButtons).toHaveLength(4)
    expect(rowButtons.every((b) => b.disabled)).toBe(true)
    wrapper.unmount()
  })
})
