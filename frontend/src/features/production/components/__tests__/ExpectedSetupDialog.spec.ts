import { describe, it, expect, vi, afterEach } from 'vitest'
import { flushPromises } from '@vue/test-utils'

import { mountWithApp } from '@/test-utils/mountWithApp'
import { makeProductionOrderResponse } from '@/test-utils/factories/productionOrder'

import type { SetExpectedSetupRequest } from '../../types/productionOrdersRequest'
import type { ProductionOrderResponse } from '../../types/productionOrdersResponse'

// Entering the expected setup with the order's edit version, and clearing it.

const setMock = vi.fn<(id: number, payload: SetExpectedSetupRequest) => Promise<ProductionOrderResponse>>()

vi.mock('../../api/setExpectedSetup', () => ({
  setExpectedSetup: (id: number, payload: SetExpectedSetupRequest) => setMock(id, payload),
}))

import ExpectedSetupDialog from '../ExpectedSetupDialog.vue'

function mountDialog(order: ProductionOrderResponse) {
  return mountWithApp(ExpectedSetupDialog, {
    props: { visible: true, order },
    attachTo: document.body,
  })
}

function button(testId: string): HTMLButtonElement | null {
  return document.querySelector(`[data-testid="${testId}"]`)
}

afterEach(() => {
  vi.clearAllMocks()
  document.body.innerHTML = ''
})

describe('ExpectedSetupDialog', () => {
  it('saves the minutes entered with the order edit version', async () => {
    const order = makeProductionOrderResponse({ id: 4, edit_version: 2 })
    setMock.mockResolvedValue({ ...order, expected_setup_minutes: 45, edit_version: 3 })
    const wrapper = mountDialog(order)
    await flushPromises()

    expect(button('expected-setup-clear')).toBeNull()
    await wrapper.findComponent({ name: 'InputNumber' }).vm.$emit('update:modelValue', 45)
    button('expected-setup-save')!.click()
    await flushPromises()

    expect(setMock).toHaveBeenCalledWith(4, { expected_setup_minutes: 45, expected_edit_version: 2 })
    expect(wrapper.emitted('saved')?.[0]?.[0]).toMatchObject({ expected_setup_minutes: 45 })

    wrapper.unmount()
  })

  it('clears an expected setup', async () => {
    const order = makeProductionOrderResponse({ id: 4, edit_version: 3, expected_setup_minutes: 45 })
    setMock.mockResolvedValue({ ...order, expected_setup_minutes: null, edit_version: 4 })
    const wrapper = mountDialog(order)
    await flushPromises()

    button('expected-setup-clear')!.click()
    await flushPromises()

    expect(setMock).toHaveBeenCalledWith(4, { expected_setup_minutes: null, expected_edit_version: 3 })

    wrapper.unmount()
  })
})
