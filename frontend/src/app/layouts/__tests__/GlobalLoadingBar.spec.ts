import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

import { i18n } from '@/core/i18n'
import GlobalLoadingBar from '../GlobalLoadingBar.vue'

/** A stand-in for the runner's CSS sweep, 1600ms a pass. */
function fakeSweep(currentTime: number) {
  let resolveFinished: () => void = () => {}
  const finished = new Promise<void>((resolve) => {
    resolveFinished = resolve
  })
  const updateTiming = vi.fn<(timing: OptionalEffectTiming) => void>()
  const sweep = {
    currentTime,
    finished,
    effect: { getComputedTiming: () => ({ duration: 1600 }), updateTiming },
  }
  return { sweep, updateTiming, end: resolveFinished }
}

function mountBar(active: boolean) {
  return mount(GlobalLoadingBar, { props: { active }, global: { plugins: [i18n] } })
}

describe('GlobalLoadingBar', () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('shows the bar only while something loads', async () => {
    const wrapper = mountBar(false)
    expect(wrapper.find('[role="progressbar"]').exists()).toBe(false)

    await wrapper.setProps({ active: true })
    expect(wrapper.find('[role="progressbar"]').exists()).toBe(true)
  })

  it('lets the runner finish its pass and fade before the bar goes', async () => {
    const wrapper = mountBar(true)
    const runner = wrapper.find('.global-loading-bar-runner').element as HTMLElement
    const { sweep, updateTiming, end } = fakeSweep(2000)
    const animate = vi.fn<(keyframes: Keyframe[], options: KeyframeAnimationOptions) => void>()
    Object.assign(runner, { getAnimations: () => [sweep], animate })

    await wrapper.setProps({ active: false })

    // 2000ms is in the second pass, which ends at 3200ms.
    expect(updateTiming).toHaveBeenCalledWith({ iterations: 2 })
    expect(animate).toHaveBeenCalledWith(
      [{ opacity: 1 }, { opacity: 0 }],
      expect.objectContaining({ duration: 1200 }),
    )
    expect(wrapper.find('[role="progressbar"]').exists()).toBe(true)

    end()
    await flushPromises()
    expect(wrapper.find('[role="progressbar"]').exists()).toBe(false)
  })

  it('keeps sweeping when loading starts again during the last pass', async () => {
    const wrapper = mountBar(true)
    const runner = wrapper.find('.global-loading-bar-runner').element as HTMLElement
    const { sweep, updateTiming, end } = fakeSweep(400)
    const fade = { cancel: vi.fn<() => void>() }
    Object.assign(runner, { getAnimations: () => [sweep], animate: () => fade })

    await wrapper.setProps({ active: false })
    await wrapper.setProps({ active: true })

    expect(fade.cancel).toHaveBeenCalled()
    expect(updateTiming).toHaveBeenLastCalledWith({ iterations: Infinity })
    end()
    await flushPromises()
    expect(wrapper.find('[role="progressbar"]').exists()).toBe(true)
  })

  it('hides at once where the sweep cannot be read', async () => {
    const wrapper = mountBar(true)

    await wrapper.setProps({ active: false })

    expect(wrapper.find('[role="progressbar"]').exists()).toBe(false)
  })
})
