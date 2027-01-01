import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

import { makeLot, makePosition } from '../../__tests__/fixtures'
import { useProductionLotsSelectionStore } from '../../stores/productionLotsSelectionStore'
import { useProductionLotsStore } from '../../../stores/productionLotsStore'

import type { LotPositionResponse } from '../../../types/productionLotsResponse'

type Call = [method: string, url: string, payload: unknown]

const calls: Call[] = []
let currentLot: unknown
const patchMock = vi.fn<() => Promise<unknown>>()
const postMock = vi.fn<() => Promise<unknown>>()

vi.mock('@/core/api', () => ({
  default: {
    get: (url: string) =>
      Promise.resolve({
        data: url.startsWith('/production-lots/')
          ? currentLot
          : { items: [], total: 0, limit: 500, skip: 0 },
      }),
    patch: (url: string, payload: unknown) => {
      calls.push(['patch', url, payload])
      return patchMock()
    },
    post: (url: string, payload: unknown) => {
      calls.push(['post', url, payload])
      return postMock()
    },
  },
}))

import LotsListManageProductionPanel from '../LotsListManageProductionPanel.vue'
import { mountWithApp } from '@/test-utils/mountWithApp'

type Step = NonNullable<LotPositionResponse['steps']>[number]

function step(id: number, overrides: Partial<Step> = {}): Step {
  return {
    ...makePosition().steps![0]!,
    id,
    sequence: id,
    fabrication_method_requires_machine: false,
    estimated_setup_minutes: 95,
    estimated_minutes_per_piece: 44.3,
    unattended_share: null,
    note: 'Seen when selected',
    ...overrides,
  } as Step
}

async function mountPanel(position: LotPositionResponse) {
  const pinia = createPinia()
  setActivePinia(pinia)
  const wrapper = mountWithApp(LotsListManageProductionPanel, {
    pinia,
    global: { stubs: { RouterLink: true } },
  })
  const selectionStore = useProductionLotsSelectionStore()
  const lotsStore = useProductionLotsStore()
  lotsStore.triggerRefresh = vi.fn<() => void>()
  selectionStore.items = [
    { lotId: 1, lotNumber: 'LOT-1', projectId: 100, madeItemPartNumber: 'PN-1', position },
  ]
  await flushPromises()

  const inputs = () => wrapper.findAllComponents({ name: 'InputNumber' })
  async function type(index: number, value: number | null): Promise<void> {
    inputs()[index]!.vm.$emit('update:modelValue', value)
    await flushPromises()
  }
  async function assign(): Promise<void> {
    await wrapper.get('.panel-footer button').trigger('click')
    await flushPromises()
  }
  return { wrapper, selectionStore, lotsStore, inputs, type, assign }
}

// The quantity comes first, then setup, per piece and unattended of each step.
const SETUP = 1
const PER_PIECE = 2
const UNATTENDED = 3

describe('LotsListManageProductionPanel step times', () => {
  beforeEach(() => {
    calls.length = 0
    patchMock.mockReset().mockResolvedValue({ data: {} })
    postMock.mockReset().mockResolvedValue({ data: {} })
  })

  it('shows the times of the step and writes none that did not change', async () => {
    const { inputs, assign } = await mountPanel(makePosition({ id: 1, steps: [step(11)] }))

    expect(inputs().slice(1).map((i) => i.props('modelValue'))).toEqual([95, 44.3, null])
    await assign()

    expect(calls.map(([method]) => method)).toEqual(['post'])
  })

  it('saves changed times before it creates the order', async () => {
    const position = makePosition({ id: 1, steps: [step(11)] })
    currentLot = makeLot([position])
    const { type, assign, selectionStore } = await mountPanel(position)

    await type(SETUP, 60)
    await type(PER_PIECE, 12.5)
    await type(UNATTENDED, 40)
    await assign()

    expect(calls.map(([method, url]) => [method, url])).toEqual([
      ['patch', '/production-lots/1/steps/11'],
      ['post', '/production-lots/1/positions/1/assign-internal'],
    ])
    expect(calls[0]![2]).toMatchObject({
      estimated_setup_minutes: 60,
      estimated_minutes_per_piece: 12.5,
      unattended_share: 40,
    })
    expect(selectionStore.items).toHaveLength(0)
  })

  it('keeps what somebody else changed on the step since it was selected', async () => {
    currentLot = makeLot([
      makePosition({
        id: 1,
        steps: [step(11, { note: 'Newer note', estimated_minutes_per_piece: 30 })],
      }),
    ])
    const { type, assign } = await mountPanel(makePosition({ id: 1, steps: [step(11)] }))

    await type(SETUP, 60)
    await assign()

    expect(calls[0]![2]).toMatchObject({
      note: 'Newer note',
      estimated_setup_minutes: 60,
      estimated_minutes_per_piece: 30,
    })
  })

  it('writes only the changed step of a position with several', async () => {
    const position = makePosition({ id: 1, steps: [step(11), step(12)] })
    currentLot = makeLot([position])
    const { wrapper, type, assign } = await mountPanel(position)

    expect(wrapper.findAll('[data-testid="step-times"]')).toHaveLength(2)
    await type(3 + SETUP, 5)
    await assign()

    expect(calls.filter(([method]) => method === 'patch').map(([, url]) => url)).toEqual([
      '/production-lots/1/steps/12',
    ])
  })

  it('does not assign a row whose times were refused', async () => {
    const position = makePosition({ id: 1, steps: [step(11)] })
    currentLot = makeLot([position])
    patchMock.mockRejectedValue(new Error('boom'))
    const { wrapper, type, assign, selectionStore } = await mountPanel(position)

    await type(SETUP, 60)
    await assign()

    expect(postMock).not.toHaveBeenCalled()
    expect(selectionStore.items).toHaveLength(1)
    expect(wrapper.find('[data-testid="manage-production-row-reason"]').exists()).toBe(true)
  })

  it('refreshes the list when the times were saved but the assignment failed', async () => {
    const position = makePosition({ id: 1, steps: [step(11)] })
    currentLot = makeLot([position])
    postMock.mockRejectedValueOnce(new Error('boom'))
    const { type, assign, lotsStore, selectionStore } = await mountPanel(position)

    await type(SETUP, 60)
    await assign()

    expect(lotsStore.triggerRefresh).toHaveBeenCalledTimes(1)
    expect(selectionStore.items).toHaveLength(1)

    // The second try finds the times saved and only assigns.
    currentLot = makeLot([
      makePosition({ id: 1, steps: [step(11, { estimated_setup_minutes: 60 })] }),
    ])
    await assign()

    expect(calls.map(([method]) => method)).toEqual(['patch', 'post', 'post'])
    expect(selectionStore.items).toHaveLength(0)
  })

  it('shows no times on a row that only routes an existing order', async () => {
    const { wrapper } = await mountPanel(
      makePosition({
        id: 1,
        kind: 'internal',
        steps: [step(11)],
        production_orders: [
          {
            id: 7,
            production_order_number: 'PO-7',
            status: 'queued',
            quantity: 5,
            machine_id: null,
            machine_pool_id: null,
            conflicts: ['no_machine_assigned'],
          } as LotPositionResponse['production_orders'][number],
        ],
      }),
    )

    expect(wrapper.find('[data-testid="step-times"]').exists()).toBe(false)
  })
})
