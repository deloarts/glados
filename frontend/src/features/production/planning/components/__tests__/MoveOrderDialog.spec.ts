import { describe, it, expect, vi, afterEach } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { AxiosError, AxiosHeaders } from 'axios'

import { mountWithApp } from '@/test-utils/mountWithApp'
import { addDays, toDateKey, todayStart } from '@/core/utils/dates'

import MoveOrderDialog from '../MoveOrderDialog.vue'

import type { BoardLane } from '../../utils/planningBoardLanes'
import type { BoardMove } from '../../composables/useBoardPlacement'
import type { ScheduleBoardOrderResponse } from '../../../types/scheduleBoardResponse'

const LATER = toDateKey(addDays(todayStart(), 3))

const order = {
  order_id: 10,
  production_order_number: 'PO-10',
  planned_start: `${LATER}T08:00:00Z`,
  status: 'queued',
} as ScheduleBoardOrderResponse

function lane(key: string, overrides: Partial<BoardLane> = {}): BoardLane {
  return { key, kind: 'machine', name: key, machineId: 1, poolId: null, memberNames: [], orders: [], rows: 1, blocks: [], ...overrides }
}

const LANES = [
  lane('pool-7', { kind: 'pool', name: 'Mills', machineId: null, poolId: 7 }),
  lane('machine-1', { name: 'Mill 1' }),
  lane('crews', { kind: 'crews', machineId: null, orders: null }),
]

function mountDialog(place: (move: BoardMove) => Promise<void>) {
  return mountWithApp(MoveOrderDialog, {
    props: { visible: true, order, from: LANES[1]!, lanes: LANES, place },
    attachTo: document.body,
  })
}

function saveButton(): HTMLButtonElement {
  return document.querySelector<HTMLButtonElement>('[data-testid="planning-move-save"]')!
}

afterEach(() => {
  document.body.innerHTML = ''
})

describe('MoveOrderDialog', () => {
  it('offers the lanes that take orders, a pool marked as one', async () => {
    const wrapper = mountDialog(vi.fn<(move: BoardMove) => Promise<void>>())
    await flushPromises()

    const options = wrapper.findComponent({ name: 'Select' }).props('options') as { key: string; label: string }[]
    expect(options).toEqual([
      { key: 'pool-7', label: 'Mills (pool)' },
      { key: 'machine-1', label: 'Mill 1' },
    ])
    wrapper.unmount()
  })

  it('moves the order to its lane on its start day unless another is picked, and closes', async () => {
    const place = vi.fn<(move: BoardMove) => Promise<void>>().mockResolvedValue(undefined)
    const wrapper = mountDialog(place)
    await flushPromises()

    saveButton().click()
    await flushPromises()

    expect(place).toHaveBeenCalledWith({ order, from: LANES[1], to: LANES[1], day: LATER })
    expect(wrapper.emitted('update:visible')).toEqual([[false]])
    wrapper.unmount()
  })

  it('asks no day for a pool', async () => {
    const place = vi.fn<(move: BoardMove) => Promise<void>>().mockResolvedValue(undefined)
    const wrapper = mountDialog(place)
    await flushPromises()

    wrapper.findComponent({ name: 'Select' }).vm.$emit('update:modelValue', 'pool-7')
    await flushPromises()

    expect(document.querySelector('[data-testid="planning-move-day"]')).toBeNull()
    saveButton().click()
    await flushPromises()
    expect(place.mock.calls[0]![0].to.key).toBe('pool-7')
    wrapper.unmount()
  })

  it('stays open with the refusal in its footer', async () => {
    const refusal = new AxiosError('refused', 'ERR_BAD_REQUEST', undefined, undefined, {
      status: 422,
      statusText: 'Unprocessable Entity',
      headers: {},
      config: { headers: new AxiosHeaders() },
      data: { detail: 'no working time left' },
    })
    const place = vi.fn<(move: BoardMove) => Promise<void>>().mockRejectedValue(refusal)
    const wrapper = mountDialog(place)
    await flushPromises()

    saveButton().click()
    await flushPromises()

    expect(wrapper.emitted('update:visible')).toBeUndefined()
    expect(document.body.textContent).toContain('no working time left')
    wrapper.unmount()
  })
})
