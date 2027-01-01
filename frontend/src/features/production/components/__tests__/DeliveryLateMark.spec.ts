import { describe, it, expect } from 'vitest'

import { mountWithApp } from '@/test-utils/mountWithApp'
import DeliveryLateMark from '../DeliveryLateMark.vue'

function markOf(delivery_late: boolean, delivery_days_late: number | null) {
  return mountWithApp(DeliveryLateMark, {
    props: { order: { delivery_late, delivery_target_date: '2026-08-20', delivery_days_late } },
  }).find('.delivery-late-mark')
}

describe('DeliveryLateMark', () => {
  it('names the target date and the days it is missed by', () => {
    expect(markOf(true, 3).attributes('aria-label')).toBe('Target date 2026-08-20, 3 days late')
    expect(markOf(true, 1).attributes('aria-label')).toBe('Target date 2026-08-20, 1 day late')
  })

  it('names the target date alone while no day count is known', () => {
    expect(markOf(true, null).attributes('aria-label')).toBe('Will miss its target date 2026-08-20')
  })

  it('draws nothing for an order in time', () => {
    expect(markOf(false, null).exists()).toBe(false)
  })
})
