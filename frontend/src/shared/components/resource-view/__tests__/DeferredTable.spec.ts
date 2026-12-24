import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { defineComponent, h } from 'vue'

import { mountWithApp } from '@/test-utils/mountWithApp'

import DeferredTable from '../DeferredTable.vue'

const TableStub = defineComponent({ name: 'TableStub', render: () => h('table') })

// Frames run only when the test paints one, so every step is explicit.
let frames: FrameRequestCallback[] = []

async function paint(wrapper: ReturnType<typeof mountTable>) {
  const due = frames
  frames = []
  due.forEach((fn) => fn(performance.now()))
  await wrapper.vm.$nextTick()
}

function mountTable(props: { loading: boolean; empty: boolean; card?: boolean }) {
  return mountWithApp(DeferredTable, { props, slots: { default: () => h(TableStub) } })
}

const skeleton = (wrapper: ReturnType<typeof mountTable>) => wrapper.find('.deferred-table-skeleton')
const content = (wrapper: ReturnType<typeof mountTable>) => wrapper.find('.deferred-table-content')

/**
 * The page paints its bars with a skeleton first, mounts the table a frame
 * later, and drops the skeleton once the table's first load has settled.
 */
describe('DeferredTable', () => {
  beforeEach(() => {
    frames = []
    vi.spyOn(window, 'requestAnimationFrame').mockImplementation((fn) => frames.push(fn))
    vi.spyOn(window, 'cancelAnimationFrame').mockImplementation(() => {})
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('shows the skeleton first and mounts the table after the next painted frame', async () => {
    const wrapper = mountTable({ loading: false, empty: false })

    expect(skeleton(wrapper).exists()).toBe(true)
    expect(wrapper.findComponent(TableStub).exists()).toBe(false)

    await paint(wrapper)
    expect(wrapper.findComponent(TableStub).exists()).toBe(false)
    await paint(wrapper)

    expect(wrapper.findComponent(TableStub).exists()).toBe(true)
  })

  it('shows rows it already has at once', async () => {
    const wrapper = mountTable({ loading: true, empty: false })
    await paint(wrapper)
    await paint(wrapper)

    expect(skeleton(wrapper).exists()).toBe(false)
    expect(content(wrapper).classes()).toContain('is-shown')
  })

  it('keeps the skeleton over an empty table until its first load ends', async () => {
    const wrapper = mountTable({ loading: false, empty: true })
    await paint(wrapper)
    await paint(wrapper)
    await wrapper.setProps({ loading: true })
    await paint(wrapper)
    await paint(wrapper)

    expect(skeleton(wrapper).exists()).toBe(true)
    expect(content(wrapper).classes()).not.toContain('is-shown')

    await wrapper.setProps({ loading: false })

    expect(skeleton(wrapper).exists()).toBe(false)
    expect(content(wrapper).classes()).toContain('is-shown')
  })

  it('shows an empty table whose load never started once the table had its chance', async () => {
    const wrapper = mountTable({ loading: false, empty: true })
    await paint(wrapper)
    await paint(wrapper)
    expect(skeleton(wrapper).exists()).toBe(true)

    await paint(wrapper)
    await paint(wrapper)

    expect(skeleton(wrapper).exists()).toBe(false)
  })

  it('never brings the skeleton back for a later load', async () => {
    const wrapper = mountTable({ loading: false, empty: false })
    await paint(wrapper)
    await paint(wrapper)

    await wrapper.setProps({ loading: true, empty: true })

    expect(skeleton(wrapper).exists()).toBe(false)
    expect(content(wrapper).classes()).toContain('is-shown')
  })

  it('draws the skeleton in a card of its own for a table that draws its own card', () => {
    expect(skeleton(mountTable({ loading: true, empty: true })).classes()).not.toContain('card')
    expect(skeleton(mountTable({ loading: true, empty: true, card: true })).classes()).toContain('card')
  })
})
