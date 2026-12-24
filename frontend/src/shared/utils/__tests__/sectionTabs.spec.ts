import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { defineComponent, type Component } from 'vue'

import { defineSectionTabs, type TabLoader } from '../sectionTabs'

const View = defineComponent({ render: () => null })

function loader(): ReturnType<typeof vi.fn<TabLoader>> {
  return vi.fn<TabLoader>(() => Promise.resolve<Component>(View))
}

describe('defineSectionTabs', () => {
  let idle: (() => void)[]

  beforeEach(() => {
    idle = []
    vi.stubGlobal('requestIdleCallback', (fn: () => void) => {
      idle.push(fn)
      return idle.length
    })
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  /** Runs the waiting idle callback and lets the load it starts settle. */
  async function runIdle() {
    const fn = idle.shift()
    fn?.()
    await flushPromises()
  }

  it('preloads the route tab, or the default tab for a missing or unknown one', () => {
    const tabs = defineSectionTabs({ first: loader(), second: loader() }, 'first')

    tabs.preload('second')
    expect(tabs.loaders.second).toHaveBeenCalledTimes(1)
    expect(tabs.loaders.first).not.toHaveBeenCalled()

    tabs.preload(undefined)
    tabs.preload('nope')
    expect(tabs.loaders.first).toHaveBeenCalledTimes(2)
  })

  it('tells its tabs from other values', () => {
    const tabs = defineSectionTabs({ first: loader() }, 'first')

    expect(tabs.isTab('first')).toBe(true)
    expect(tabs.isTab('toString')).toBe(false)
    expect(tabs.isTab(['first'])).toBe(false)
  })

  it('loads the idle tabs one after another, each in an idle moment of its own', async () => {
    const tabs = defineSectionTabs({ first: loader(), second: loader(), third: loader() }, 'first')

    tabs.preloadWhenIdle(['second', 'third'])
    expect(tabs.loaders.second).not.toHaveBeenCalled()

    await runIdle()
    expect(tabs.loaders.second).toHaveBeenCalledTimes(1)
    expect(tabs.loaders.third).not.toHaveBeenCalled()

    await runIdle()
    expect(tabs.loaders.third).toHaveBeenCalledTimes(1)
    expect(idle).toHaveLength(1)
    await runIdle()
    expect(idle).toHaveLength(0)
    expect(tabs.loaders.first).not.toHaveBeenCalled()
  })

  it('goes on with the next tab when a load fails', async () => {
    const failing = vi.fn<TabLoader>(() => Promise.reject(new Error('offline')))
    const tabs = defineSectionTabs({ first: loader(), second: failing, third: loader() }, 'first')

    tabs.preloadWhenIdle(['second', 'third'])
    await runIdle()
    await runIdle()

    expect(failing).toHaveBeenCalledTimes(1)
    expect(tabs.loaders.third).toHaveBeenCalledTimes(1)
  })
})
