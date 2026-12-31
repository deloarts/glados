import { describe, it, expect, vi, beforeEach } from 'vitest'
import { flushPromises } from '@vue/test-utils'

import { mountWithApp } from '@/test-utils/mountWithApp'
import type { QuoteRequestAwardRequest } from '../types/quoteRequestsRequest'
import type { QuoteRequestAwardResponse, QuoteRequestResponse } from '../types/quoteRequestsResponse'
import { makeLine, makeRequest, makeRow } from './quoteRequestFixtures'

const awardMock =
  vi.fn<(id: number, payload: QuoteRequestAwardRequest) => Promise<QuoteRequestAwardResponse>>()
vi.mock('../api/awardQuoteRequest', () => ({
  awardQuoteRequest: (id: number, payload: QuoteRequestAwardRequest) => awardMock(id, payload),
}))
vi.mock('../api/getSupplierDraftOrders', () => ({
  getSupplierDraftOrders: () => Promise.resolve([]),
}))

import QuoteAwardDialog from '../components/QuoteAwardDialog.vue'

interface AwardDialogVm {
  open(request: QuoteRequestResponse, chosen: Map<number, number>): Promise<void>
}

describe('QuoteAwardDialog', () => {
  beforeEach(() => {
    awardMock.mockReset().mockResolvedValue({
      request: makeRequest({ status: 'awarded' }),
      orders: [
        {
          order_id: 40,
          order_number: 'ORD-26-00040',
          supplier_id: 21,
          supplier_name: 'Acme',
          created: true,
          line_ids: [1],
        },
      ],
      warnings: [{ line_id: 1, kind: 'share_capped', message: 'Line 1: demand #3 took 2.' }],
    })
  })

  it('books the offer costs of the lines a supplier won and shows what the award did', async () => {
    const request = makeRequest({
      lines: [makeLine({ id: 1 }), makeLine({ id: 2, position: 2 })],
      suppliers: [
        makeRow({
          id: 11,
          extra_costs: [
            { kind: 'shipping', amount: 1500, position: 1, label: null, note: null, line_id: null },
            { kind: 'setup', amount: 900, position: 2, label: null, note: null, line_id: 2 },
          ],
        }),
      ],
    })
    const wrapper = mountWithApp(QuoteAwardDialog, {
      attachTo: document.body,
      props: { current: request },
    })
    await (wrapper.vm as unknown as AwardDialogVm).open(request, new Map([[1, 11]]))
    await flushPromises()

    ;(document.body.querySelector('[data-testid="award-submit"]') as HTMLButtonElement).click()
    await flushPromises()

    expect(awardMock).toHaveBeenCalledWith(7, {
      expected_edit_version: 2,
      awards: [{ line_id: 1, supplier_row_id: 11 }],
      suppliers: [
        {
          supplier_row_id: 11,
          target_order_id: null,
          extra_costs: [{ kind: 'shipping', amount: 1500, label: null, note: null, line_id: null }],
        },
      ],
    })
    expect(document.body.textContent).toContain('ORD-26-00040')
    expect(document.body.textContent).toContain('Line 1: demand #3 took 2.')
    wrapper.unmount()
  })

  it('disables Award and names the reason once the request moved', async () => {
    const request = makeRequest({ lines: [makeLine({ id: 1 })], suppliers: [makeRow({ id: 11 })] })
    const wrapper = mountWithApp(QuoteAwardDialog, {
      attachTo: document.body,
      props: { current: request },
    })
    await (wrapper.vm as unknown as AwardDialogVm).open(request, new Map([[1, 11]]))
    await flushPromises()
    const submit = () => document.body.querySelector<HTMLButtonElement>('[data-testid="award-submit"]')!
    expect(submit().disabled).toBe(false)

    await wrapper.setProps({ current: { ...request, edit_version: request.edit_version + 1 } })

    expect(submit().disabled).toBe(true)
    expect(document.body.querySelector('[data-testid="award-stale"]')?.textContent).toContain(
      'an offer may differ now',
    )
    wrapper.unmount()
  })

  it('asks the page to reload when the award is refused', async () => {
    awardMock.mockRejectedValue(new Error('409'))
    const request = makeRequest({ lines: [makeLine({ id: 1 })], suppliers: [makeRow({ id: 11 })] })
    const wrapper = mountWithApp(QuoteAwardDialog, {
      attachTo: document.body,
      props: { current: request },
    })
    await (wrapper.vm as unknown as AwardDialogVm).open(request, new Map([[1, 11]]))
    await flushPromises()

    ;(document.body.querySelector('[data-testid="award-submit"]') as HTMLButtonElement).click()
    await flushPromises()

    expect(wrapper.emitted('failed')).toHaveLength(1)
    wrapper.unmount()
  })

  it('leaves the offer-wide costs out for a supplier that already won a line and says so', async () => {
    const request = makeRequest({
      lines: [
        makeLine({ id: 1, state: 'awarded', awarded_supplier_id: 11 }),
        makeLine({ id: 2, position: 2 }),
      ],
      suppliers: [
        makeRow({
          id: 11,
          extra_costs: [
            { kind: 'shipping', amount: 1500, position: 1, label: null, note: null, line_id: null },
            { kind: 'setup', amount: 900, position: 2, label: null, note: null, line_id: 2 },
          ],
        }),
      ],
    })
    const wrapper = mountWithApp(QuoteAwardDialog, {
      attachTo: document.body,
      props: { current: request },
    })
    await (wrapper.vm as unknown as AwardDialogVm).open(request, new Map([[2, 11]]))
    await flushPromises()
    expect(document.body.querySelector('[data-testid="award-costs-hint"]')).not.toBeNull()

    ;(document.body.querySelector('[data-testid="award-submit"]') as HTMLButtonElement).click()
    await flushPromises()

    const [, payload] = awardMock.mock.calls[0]!
    expect(payload.suppliers![0]!.extra_costs!.map((c) => c.kind)).toEqual(['setup'])
    wrapper.unmount()
  })
})
