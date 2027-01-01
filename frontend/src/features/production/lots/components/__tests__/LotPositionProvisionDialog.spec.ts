import { describe, it, expect, vi, beforeEach } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { flushPromises } from '@vue/test-utils'
import InputNumber from 'openvue/inputnumber'

import { mountWithApp } from '@/test-utils/mountWithApp'

const getMock = vi.fn<(url: string) => Promise<unknown>>()
const postMock = vi.fn<(url: string, payload: unknown) => Promise<unknown>>()

vi.mock('@/core/api', () => ({
  default: {
    get: (url: string) => getMock(url),
    post: (url: string, payload: unknown) => postMock(url, payload),
  },
}))

import LotPositionProvisionDialog from '../LotPositionProvisionDialog.vue'
import type { LotPositionResponse } from '../../../types/productionLotsResponse'

async function openDialog() {
  const pinia = createPinia()
  setActivePinia(pinia)
  const wrapper = mountWithApp(LotPositionProvisionDialog, {
    pinia,
    props: { lotId: 1, position: { id: 4 } as LotPositionResponse, visible: false },
  })
  await wrapper.setProps({ visible: true })
  await flushPromises()
  return wrapper
}

const form = () => document.querySelector<HTMLFormElement>('.provision-form')!

describe('LotPositionProvisionDialog', () => {
  beforeEach(() => {
    getMock.mockReset().mockResolvedValue({ data: [] })
    postMock.mockReset().mockResolvedValue({ data: {} })
  })

  it('treats a stored booking as done although the list can not be read again', async () => {
    const wrapper = await openDialog()
    const quantity = wrapper.findComponent(InputNumber)
    quantity.vm.$emit('update:modelValue', 3)
    await flushPromises()
    getMock.mockRejectedValue(new Error('offline'))

    form().dispatchEvent(new Event('submit'))
    await flushPromises()

    expect(quantity.props('modelValue')).toBeNull()
    expect(document.querySelector('.provision-form [role="alert"]')).toBeNull()

    form().dispatchEvent(new Event('submit'))
    await flushPromises()
    expect(postMock).toHaveBeenCalledTimes(1)
    wrapper.unmount()
  })

  it('keeps the quantity and shows a message when the booking is refused', async () => {
    const wrapper = await openDialog()
    const quantity = wrapper.findComponent(InputNumber)
    quantity.vm.$emit('update:modelValue', 3)
    await flushPromises()
    postMock.mockRejectedValue(new Error('refused'))

    form().dispatchEvent(new Event('submit'))
    await flushPromises()

    expect(quantity.props('modelValue')).toBe(3)
    expect(document.querySelector('.provision-form [role="alert"]')).not.toBeNull()
    wrapper.unmount()
  })
})
