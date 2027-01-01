import { describe, expect, it } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { ref } from 'vue'

import { mountWithApp } from '@/test-utils/mountWithApp'
import type { SequenceDocument } from '../../composables/useSequenceDocument'
import type { SequenceTiming } from '../../composables/useSequenceTiming'
import type { CycleEstimate, PassEstimate } from '../../utils/timing'
import SequenceInfo from '../SequenceInfo.vue'

const pass = (ms: number, unestimated = 0): PassEstimate => ({ ms, unestimated, stepKeys: ['s1'] })

function cycleText(cycle: CycleEstimate): string {
  const pinia = createPinia()
  setActivePinia(pinia)
  const doc = {
    sequence: ref({
      document_number: 'FS-1',
      revision: 1,
      product_id: 3,
      product_number: 'M26001',
      creator_full_name: 'Anna Muster',
      created: '2026-10-24T08:00:00Z',
      changed: '2026-10-24T08:00:00Z',
    }),
    lock: { editing: ref(false) },
    dirty: ref(false),
  } as unknown as SequenceDocument
  const timing = { cycle: ref(cycle), variantId: ref(null), names: {} } as unknown as SequenceTiming
  const wrapper = mountWithApp(SequenceInfo, {
    pinia,
    props: { doc, timing },
    global: { stubs: { SequenceStatusTag: true, RouterLink: true }, directives: { tooltip: {} } },
  })
  return wrapper.find('[data-testid="sequence-info-cycle"]').text()
}

describe('SequenceInfo', () => {
  it('shows at least for a worst case that is a lower bound', () => {
    expect(cycleText({ picked: pass(2000), worst: pass(12400), worstIsLowerBound: true })).toBe(
      'Cycle 2.0 s · worst case at least 12.4 s',
    )
    expect(cycleText({ picked: pass(2000), worst: pass(2000), worstIsLowerBound: true })).toBe(
      'Cycle 2.0 s · worst case at least 2.0 s',
    )
  })

  it('says at least once when the worst case also has unestimated steps', () => {
    expect(cycleText({ picked: pass(2000), worst: pass(3000, 2), worstIsLowerBound: true })).toBe(
      'Cycle 2.0 s · worst case at least 3.0 s, 2 steps unestimated',
    )
  })

  it('hides the worst case when it equals the picked pass and is exact', () => {
    expect(cycleText({ picked: pass(2000), worst: pass(2000), worstIsLowerBound: false })).toBe('Cycle 2.0 s')
  })
})
