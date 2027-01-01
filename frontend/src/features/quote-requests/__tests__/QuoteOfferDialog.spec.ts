import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'

import { mountWithApp } from '@/test-utils/mountWithApp'
import { makeLine, makeQuote, makeRequest, makeRow } from './quoteRequestFixtures'

const saveQuoteRequestOffer = vi.fn<(...args: unknown[]) => Promise<unknown>>()
vi.mock('../api/saveQuoteRequestOffer', () => ({
  saveQuoteRequestOffer: (...args: unknown[]) => saveQuoteRequestOffer(...args),
}))

import QuoteOfferDialog from '../components/QuoteOfferDialog.vue'

describe('QuoteOfferDialog', () => {
  afterEach(() => {
    document.body.innerHTML = ''
  })

  it('sends a line that has only a minimum quantity, and leaves an empty one out', async () => {
    const supplier = makeRow({ quotes: [makeQuote({ line_id: 1, min_quantity: 25 })] })
    const request = makeRequest({ lines: [makeLine({ id: 1 }), makeLine({ id: 2, position: 2 })], suppliers: [supplier] })
    saveQuoteRequestOffer.mockResolvedValue(request)
    const wrapper = mountWithApp(QuoteOfferDialog, { attachTo: document.body })
    ;(wrapper.vm as unknown as { open: (r: unknown, s: unknown) => void }).open(request, supplier)
    await flushPromises()

    await wrapper
      .findAllComponents({ name: 'Button' })
      .find((button) => button.props('label') === 'Save')!
      .trigger('click')
    await flushPromises()

    expect(saveQuoteRequestOffer).toHaveBeenCalledWith(
      7,
      11,
      expect.objectContaining({ quotes: [expect.objectContaining({ line_id: 1, min_quantity: 25, unit_price: null })] }),
    )
    wrapper.unmount()
  })
})
