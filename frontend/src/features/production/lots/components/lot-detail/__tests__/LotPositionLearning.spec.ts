import { describe, it, expect, vi, beforeEach } from 'vitest'
import { flushPromises } from '@vue/test-utils'

import { mountWithApp } from '@/test-utils/mountWithApp'

import LotPositionLearning from '../LotPositionLearning.vue'
import { makePosition } from '../../../__tests__/fixtures'
import { setLotPositionComplexity } from '../../../api/setLotPositionComplexity'
import type { LearnedEstimate } from '../../../../learning/types/learnedEstimates'

vi.mock('../../../api/setLotPositionComplexity', () => ({
  setLotPositionComplexity: vi.fn<typeof setLotPositionComplexity>(),
}))

const ESTIMATE: LearnedEstimate = {
  source: 'glados',
  level: 'key',
  factor: 1.1,
  samples: 3,
  estimate_minutes: 30,
  learned_minutes: 33,
  spread: null,
}

function mount(props: Partial<InstanceType<typeof LotPositionLearning>['$props']> = {}) {
  return mountWithApp(LotPositionLearning, {
    props: {
      position: makePosition({ id: 7, lot_id: 3, expected_complexity: 'normal' }),
      estimate: ESTIMATE,
      learningOn: true,
      blockedReason: '',
      ...props,
    },
  })
}

describe('LotPositionLearning', () => {
  beforeEach(() => {
    vi.mocked(setLotPositionComplexity).mockReset()
    vi.mocked(setLotPositionComplexity).mockResolvedValue(makePosition({ id: 7 }))
  })

  it('saves a picked complexity for the position and reports the change', async () => {
    const wrapper = mount()

    wrapper.findComponent({ name: 'Select' }).vm.$emit('update:modelValue', 'very')
    await flushPromises()

    expect(setLotPositionComplexity).toHaveBeenCalledWith(3, 7, 'very')
    expect(wrapper.emitted('changed')).toHaveLength(1)
  })

  it('clears the complexity with null', async () => {
    const wrapper = mount()

    wrapper.findComponent({ name: 'Select' }).vm.$emit('update:modelValue', null)
    await flushPromises()

    expect(setLotPositionComplexity).toHaveBeenCalledWith(3, 7, null)
  })

  it('disables the select with its reason when the edit is blocked', () => {
    const wrapper = mount({ blockedReason: 'Requires the permission Write Lots.' })

    expect(wrapper.findComponent({ name: 'Select' }).props('disabled')).toBe(true)
  })

  it('shows the learned value only while learning is on', () => {
    expect(mount().text()).toContain('1.10')
    expect(mount({ learningOn: false }).text()).not.toContain('Learned')
  })
})
