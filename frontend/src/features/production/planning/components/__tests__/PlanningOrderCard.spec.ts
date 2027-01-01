import { describe, it, expect, vi, afterEach, beforeEach } from 'vitest'
import { flushPromises, type VueWrapper } from '@vue/test-utils'

import { mountWithApp } from '@/test-utils/mountWithApp'

import type { ScheduleBoardOrderResponse } from '../../../types/scheduleBoardResponse'

// The thumbnail reads the item's pictures through @/core/api.
vi.mock('@/core/api', () => ({
  default: {
    get: vi.fn<() => Promise<unknown>>().mockResolvedValue({ data: [] }),
  },
}))

import PlanningOrderCard from '../PlanningOrderCard.vue'

function makeOrder(overrides: Partial<ScheduleBoardOrderResponse> = {}): ScheduleBoardOrderResponse {
  return {
    order_id: 1,
    production_order_number: 'PO-1',
    lot_id: 1,
    lot_number: 'LOT-1',
    committed_day: '2026-08-24',
    delivery_late: false,
    committed_day_late: false,
    delivery_target_date: null,
    delivery_days_late: null,
    lot_released: true,
    edit_version: 0,
    estimated_duration_minutes: 90,
    project_number: 'P-1',
    made_item_id: 1,
    made_item_part_number: 'PN-1',
    made_item_revision: 'A',
    quantity: 10,
    queue_sequence: 1,
    status: 'queued',
    pinned: false,
    planned_start: '2026-08-25T10:00:00Z',
    planned_end: '2026-08-25T12:00:00Z',
    lot_position_sequence: 2,
    lot_position_count: 3,
    conflicts: ['waiting_on_material'],
    machine_pool_id: 5,
    is_floating: true,
    trial_machine_id: 1,
    ...overrides,
  }
}

let wrapper: VueWrapper | null = null
let anchor: HTMLElement

function mountCard() {
  wrapper = mountWithApp(PlanningOrderCard, {
    props: { machineNamesById: { 1: 'Lathe 1' } },
    attachTo: document.body,
  })
  return wrapper.vm as unknown as {
    open: (event: Event, order: ScheduleBoardOrderResponse, overdueSince: string | null) => void
    close: () => void
  }
}

function hoverEvent(): Event {
  return { currentTarget: anchor } as unknown as Event
}

function cardText(): string {
  return document.querySelector('[data-testid="planning-order-card"]')?.textContent ?? ''
}

describe('PlanningOrderCard', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    anchor = document.createElement('div')
    document.body.appendChild(anchor)
  })

  afterEach(() => {
    wrapper?.unmount()
    wrapper = null
    vi.useRealTimers()
    document.body.innerHTML = ''
  })

  it('opens after a short rest with the item, the order, lot, step, project and where it stands', async () => {
    const card = mountCard()

    card.open(hoverEvent(), makeOrder({ committed_day_late: true }), '2026-08-21')
    await flushPromises()
    expect(cardText()).toBe('')

    vi.advanceTimersByTime(300)
    await flushPromises()
    const text = cardText()
    for (const part of ['PN-1', 'Quantity 10', 'Likely Lathe 1', 'PO-1', 'LOT-1', '2/3', 'P-1']) {
      expect(text).toContain(part)
    }
    expect(text).toContain('Committed for 2026-08-24, will not start that day')
    expect(text).toContain('Overdue, should have ended on 2026-08-21')
    expect(text).not.toContain('productionQueue.conflicts')
  })

  it('names delivery late with its target date', async () => {
    const card = mountCard()

    card.open(
      hoverEvent(),
      makeOrder({ delivery_late: true, delivery_target_date: '2026-08-20', delivery_days_late: 5 }),
      null,
    )
    vi.advanceTimersByTime(300)
    await flushPromises()

    expect(cardText()).toContain('Target date 2026-08-20, 5 days late')
    // The committed day is a question of its own, and the server says it holds.
    expect(cardText()).toContain('Committed for 2026-08-24')
    expect(cardText()).not.toContain('will not start that day')
  })

  it('names a provisional order as such and closes after the mouse leaves', async () => {
    const card = mountCard()

    card.open(hoverEvent(), makeOrder({ committed_day: null, is_floating: false, conflicts: [] }), null)
    vi.advanceTimersByTime(300)
    await flushPromises()
    expect(cardText()).toContain('Provisional')
    expect(cardText()).not.toContain('Likely')

    card.close()
    vi.advanceTimersByTime(150)
    await flushPromises()
    vi.runAllTimers()
    await flushPromises()
    expect(document.querySelector('[data-testid="planning-order-card"]')).toBeNull()
  })
})
