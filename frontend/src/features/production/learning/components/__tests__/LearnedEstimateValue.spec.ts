import { describe, it, expect } from 'vitest'

import { mountWithApp } from '@/test-utils/mountWithApp'

import LearnedEstimateValue from '../LearnedEstimateValue.vue'
import type { LearnedEstimate } from '../../types/learnedEstimates'

function makeEstimate(overrides: Partial<LearnedEstimate> = {}): LearnedEstimate {
  return {
    source: 'pdm',
    level: 'methods',
    factor: 1.3,
    samples: 14,
    estimate_minutes: 60,
    learned_minutes: 78,
    spread: 0.2,
    ...overrides,
  }
}

describe('LearnedEstimateValue', () => {
  it('shows the learned minutes with the source, factor, samples and level', () => {
    const wrapper = mountWithApp(LearnedEstimateValue, { props: { estimate: makeEstimate() } })

    const text = wrapper.text()
    expect(text).toContain('1 h 18 min')
    expect(text).toContain('PDM × 1.30')
    expect(text).toContain('14 orders')
    expect(text).toContain('same methods')
  })

  it('names plain minutes per piece for the source without an estimate', () => {
    const wrapper = mountWithApp(LearnedEstimateValue, {
      props: {
        estimate: makeEstimate({ source: 'none', factor: 2.5, learned_minutes: 2.5, samples: 1 }),
        perPiece: true,
      },
    })

    const text = wrapper.text()
    expect(text).toContain('2.5 min')
    expect(text).toContain('Actual minutes 2.5 min per piece')
    expect(text).toContain('1 order')
  })

  it('says there are not enough samples while nothing is learned', () => {
    const wrapper = mountWithApp(LearnedEstimateValue, {
      props: { estimate: makeEstimate({ level: 'anchor', samples: 0, learned_minutes: null }) },
    })

    expect(wrapper.text()).toBe('Not enough samples yet')
  })
})
