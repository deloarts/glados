import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'

import { mountWithApp } from '@/test-utils/mountWithApp'
import type { PlanningExceptionResponse } from '../../types/planningExceptionResponse'

const getPlanningExceptions = vi.fn<() => Promise<PlanningExceptionResponse[]>>()
vi.mock('../../api/getPlanningExceptions', () => ({ getPlanningExceptions: () => getPlanningExceptions() }))

let refresh: () => void = () => {}
vi.mock('@/core/realtime/useLiveRefresh', () => ({
  useLiveRefresh: (_resources: string[], handler: () => void) => {
    refresh = handler
  },
}))

import ProductionExceptionsView from '../ProductionExceptionsView.vue'

const FAILED = 'The planning exceptions could not be loaded.'

async function mountView() {
  const wrapper = mountWithApp(ProductionExceptionsView, {
    global: { stubs: { PlanningExceptionsTable: { props: ['rows'], template: '<p class="rows">{{ rows.length }}</p>' }, HelpButton: true } },
  })
  await flushPromises()
  return wrapper
}

describe('ProductionExceptionsView', () => {
  beforeEach(() => {
    getPlanningExceptions.mockReset()
  })

  it('shows an error with Reload when the first load fails', async () => {
    getPlanningExceptions.mockRejectedValueOnce(new Error('offline'))
    const wrapper = await mountView()
    expect(wrapper.text()).toContain(FAILED)
    expect(wrapper.text()).not.toContain('No exceptions')

    getPlanningExceptions.mockResolvedValueOnce([])
    await wrapper.get('.empty-state button').trigger('click')
    await flushPromises()

    expect(wrapper.text()).not.toContain(FAILED)
    expect(wrapper.text()).toContain('No exceptions')
    wrapper.unmount()
  })

  it('keeps the rows when a refresh fails', async () => {
    getPlanningExceptions.mockResolvedValueOnce([{ kind: 'x' } as unknown as PlanningExceptionResponse])
    const wrapper = await mountView()
    getPlanningExceptions.mockRejectedValueOnce(new Error('offline'))
    refresh()
    await flushPromises()

    expect(wrapper.get('.rows').text()).toBe('1')
    expect(wrapper.text()).not.toContain(FAILED)
    wrapper.unmount()
  })
})
