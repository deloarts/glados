import { describe, it, expect } from 'vitest'
import { flushPromises } from '@vue/test-utils'

import { mountWithApp } from '@/test-utils/mountWithApp'
import { makePosition } from '../../../__tests__/fixtures'

import LotPositionStepsTable from '../LotPositionStepsTable.vue'
import type { LotStepResponse } from '../../../../types/productionLotsResponse'

function stepWithShare(share: number | null): LotStepResponse {
  const [step] = makePosition().steps
  return { ...step!, unattended_share: share }
}

describe('LotPositionStepsTable', () => {
  it('shows a step\'s own unattended share', async () => {
    const wrapper = mountWithApp(LotPositionStepsTable, {
      props: { steps: [stepWithShare(40)], quantity: 5 },
    })
    await flushPromises()

    expect(wrapper.text()).toContain('40 %')
  })

  it('leaves the share empty when the step takes the machine default', async () => {
    const wrapper = mountWithApp(LotPositionStepsTable, {
      props: { steps: [stepWithShare(null)], quantity: 5 },
    })
    await flushPromises()

    expect(wrapper.text()).not.toContain('%')
  })
})
