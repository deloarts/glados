import { describe, it, expect, vi, afterEach } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import Tooltip from 'openvue/tooltip'

import { mountWithApp } from '@/test-utils/mountWithApp'
import { i18n } from '@/core/i18n'
import { formatISODate } from '@/core/utils/dates'

import type {
  CommitmentOverviewResponse,
  ExtendCommitmentRequest,
  ExtendCommitmentResponse,
} from '../../../types/scheduleBoardResponse'

// The overview per resource, the list of committed orders whose forecast
// left their day with the re-date option, and the one-click extension.

const getOverviewMock = vi.fn<() => Promise<CommitmentOverviewResponse>>()
const extendMock = vi.fn<(payload: ExtendCommitmentRequest) => Promise<ExtendCommitmentResponse>>()

vi.mock('../../../api/getCommitmentOverview', () => ({
  getCommitmentOverview: () => getOverviewMock(),
}))
vi.mock('../../../api/extendCommitment', () => ({
  extendCommitment: (payload: ExtendCommitmentRequest) => extendMock(payload),
}))

import ExtendCommitmentDialog from '../ExtendCommitmentDialog.vue'

function makeOverview(overrides: Partial<CommitmentOverviewResponse> = {}): CommitmentOverviewResponse {
  return {
    horizon_working_days: 5,
    committed_through: '2026-12-22',
    dispatch_tolerance: 3,
    stale_after_working_days: 2,
    resources: [
      {
        machine_id: 1,
        machine_pool_id: null,
        name: 'CNC 1',
        committed_through: '2026-12-18',
        last_commit: '2026-12-11',
        stale: false,
        new_orders: 2,
      },
      {
        machine_id: null,
        machine_pool_id: null,
        name: '',
        committed_through: null,
        last_commit: null,
        stale: true,
        new_orders: 1,
      },
    ],
    shifted: [],
    ...overrides,
  }
}

function mountDialog() {
  return mountWithApp(ExtendCommitmentDialog, {
    props: { visible: true },
    global: { directives: { tooltip: Tooltip } },
    attachTo: document.body,
  })
}

function extendButton(): HTMLButtonElement {
  return document.querySelector('[data-testid="commitment-extend"]') as HTMLButtonElement
}

afterEach(() => {
  vi.clearAllMocks()
  document.body.innerHTML = ''
})

describe('ExtendCommitmentDialog', () => {
  it('lists each resource with its standing and counts the orders to commit', async () => {
    getOverviewMock.mockResolvedValue(makeOverview())
    const wrapper = mountDialog()
    await flushPromises()

    const text = document.body.textContent ?? ''
    expect(text).toContain('CNC 1')
    expect(text).toContain(i18n.global.t('productionSchedule.commitment.manualWork'))
    expect(text).toContain(i18n.global.t('productionSchedule.commitment.stale'))
    expect(text).toContain(i18n.global.t('productionSchedule.commitment.current'))
    expect(text).toContain(
      i18n.global.t('productionSchedule.commitment.summary', { count: 3, resources: 2 }),
    )
    expect(document.querySelector('[data-testid="commitment-redate"]')).toBeNull()

    wrapper.unmount()
  })

  it('offers re-dating once a committed order left its day and sends it with the extension', async () => {
    getOverviewMock.mockResolvedValue(
      makeOverview({
        shifted: [
          {
            order_id: 4,
            production_order_number: 'PO-4',
            lot_number: 'LOT-4',
            committed_day: '2026-12-17',
            forecast_day: '2026-12-18',
          },
        ],
      }),
    )
    extendMock.mockResolvedValue({ committed: 3, redated: 1, promises: 0, committed_through: '2026-12-22' })
    const wrapper = mountDialog()
    await flushPromises()

    const redate = document.querySelector('[data-testid="commitment-redate"] input') as HTMLInputElement
    redate.click()
    extendButton().click()
    await flushPromises()

    expect(extendMock).toHaveBeenCalledWith({ redate: true })
    expect(wrapper.emitted('extended')).toHaveLength(1)
    expect(wrapper.emitted('update:visible')?.at(-1)).toEqual([false])

    wrapper.unmount()
  })

  it('lists each order that left its committed day with both days', async () => {
    getOverviewMock.mockResolvedValue(
      makeOverview({
        shifted: [
          {
            order_id: 4,
            production_order_number: 'PO-4',
            lot_number: 'LOT-4',
            committed_day: '2026-12-17',
            forecast_day: '2026-12-18',
          },
        ],
      }),
    )
    const wrapper = mountDialog()
    await flushPromises()

    const table = document.querySelector('[data-testid="commitment-shifted"]')
    expect(table?.textContent).toContain('PO-4')
    expect(table?.textContent).toContain('LOT-4')
    expect(table?.textContent).toContain(formatISODate('2026-12-17'))
    expect(table?.textContent).toContain(formatISODate('2026-12-18'))

    wrapper.unmount()
  })

  it('shows no shifted list while every committed order keeps its day', async () => {
    getOverviewMock.mockResolvedValue(makeOverview())
    const wrapper = mountDialog()
    await flushPromises()

    expect(document.querySelector('[data-testid="commitment-overview"]')).not.toBeNull()
    expect(document.querySelector('[data-testid="commitment-shifted"]')).toBeNull()

    wrapper.unmount()
  })

  it('stays open with the server message when the extension fails', async () => {
    getOverviewMock.mockResolvedValue(makeOverview())
    extendMock.mockRejectedValue({ isAxiosError: true, response: { status: 409, data: { detail: 'Nope.' } } })
    const wrapper = mountDialog()
    await flushPromises()

    extendButton().click()
    await flushPromises()

    expect(wrapper.emitted('extended')).toBeUndefined()
    expect(document.body.textContent).toContain('Nope.')

    wrapper.unmount()
  })
})
