import { describe, it, expect, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'

import { mountWithApp } from '@/test-utils/mountWithApp'
import type { QuoteRequestResponse } from '../types/quoteRequestsResponse'
import { makeRequest } from './quoteRequestFixtures'

vi.mock('../api/updateQuoteRequest', () => ({ updateQuoteRequest: vi.fn<() => Promise<unknown>>() }))

import QuoteRequestEditDialog from '../components/QuoteRequestEditDialog.vue'

describe('QuoteRequestEditDialog', () => {
  it('disables Save once the request moved', async () => {
    const request = makeRequest()
    const wrapper = mountWithApp(QuoteRequestEditDialog, {
      attachTo: document.body,
      props: { current: request },
    })
    ;(wrapper.vm as unknown as { open(target: QuoteRequestResponse): void }).open(request)
    await flushPromises()
    const submit = () => document.body.querySelector<HTMLButtonElement>('[data-testid="edit-submit"]')!
    expect(submit().disabled).toBe(false)

    await wrapper.setProps({ current: { ...request, edit_version: request.edit_version + 1 } })

    expect(submit().disabled).toBe(true)
    expect(document.body.textContent).toContain('This request was changed after you opened the dialog')
    wrapper.unmount()
  })
})
