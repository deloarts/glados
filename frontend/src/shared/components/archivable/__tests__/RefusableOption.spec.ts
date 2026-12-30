import { describe, expect, it, vi } from 'vitest'
import { defineComponent, h } from 'vue'

import { mountWithApp } from '@/test-utils/mountWithApp'

import RefusableOption from '../RefusableOption.vue'

function mountInOption(reason: string | null) {
  const picked = vi.fn<() => void>()
  const focused = vi.fn<() => void>()
  const Option = defineComponent({
    render: () => h('li', { onMousedown: picked, onMousemove: focused }, [h(RefusableOption, { reason }, () => 'Mill')]),
  })
  return { wrapper: mountWithApp(Option, {}), picked, focused }
}

describe('RefusableOption', () => {
  it('lets an open option be picked', async () => {
    const { wrapper, picked } = mountInOption(null)
    await wrapper.get('.refusable-option').trigger('mousedown')
    expect(picked).toHaveBeenCalledOnce()
    expect(wrapper.find('[data-testid="refused-option"]').exists()).toBe(false)
  })

  it('keeps a refused option from being picked', async () => {
    const { wrapper, picked, focused } = mountInOption('Archived.')
    await wrapper.get('[data-testid="refused-option"]').trigger('mousedown')
    await wrapper.get('[data-testid="refused-option"]').trigger('mousemove')
    expect(picked).not.toHaveBeenCalled()
    expect(focused).not.toHaveBeenCalled()
  })
})
