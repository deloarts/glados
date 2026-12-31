import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { effectScope } from 'vue'

import type { OrderResponse } from '../../types/ordersResponse'

const getOrder = vi.fn<(id: number) => Promise<OrderResponse>>()
vi.mock('../../api/getOrder', () => ({ getOrder: (id: number) => getOrder(id) }))

import { useOrderDetail } from '../useOrderDetail'

const order = (status: string) => ({ id: 7, status }) as unknown as OrderResponse

describe('useOrderDetail', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it('keeps the newer answer when an older one arrives late', async () => {
    const answers: ((value: OrderResponse) => void)[] = []
    getOrder.mockImplementation(() => new Promise((resolve) => answers.push(resolve)))
    const scope = effectScope()
    const page = scope.run(() => useOrderDetail(7))!
    void page.reload({ quiet: true })

    answers[1]!(order('ordered'))
    await flushPromises()
    answers[0]!(order('draft'))
    await flushPromises()

    expect(page.order.value?.status).toBe('ordered')
    expect(page.loading.value).toBe(false)
    scope.stop()
  })

  it('stays loading until the newest request answers', async () => {
    const answers: { resolve: (value: OrderResponse) => void; reject: (e: Error) => void }[] = []
    getOrder.mockImplementation(() => new Promise((resolve, reject) => answers.push({ resolve, reject })))
    const scope = effectScope()
    const page = scope.run(() => useOrderDetail(7))!
    void page.reload({ quiet: true })

    answers[0]!.reject(new Error('offline'))
    await flushPromises()
    expect(page.loading.value).toBe(true)
    expect(page.loadError.value).toBe(false)

    answers[1]!.resolve(order('ordered'))
    await flushPromises()
    expect(page.loading.value).toBe(false)
    scope.stop()
  })
})
