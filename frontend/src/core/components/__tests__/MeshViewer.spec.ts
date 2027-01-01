import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'

import { mountWithApp } from '@/test-utils/mountWithApp'

const { rendererCreated } = vi.hoisted(() => ({ rendererCreated: vi.fn<() => void>() }))

// WebGL does not exist in jsdom. The renderer only records that it was built.
vi.mock('three', () => ({
  Scene: class {},
  PerspectiveCamera: class {
    up = { set: () => {} }
  },
  WebGLRenderer: class {
    constructor() {
      rendererCreated()
      throw new Error('no WebGL')
    }
  },
}))
vi.mock('three/examples/jsm/controls/OrbitControls.js', () => ({ OrbitControls: class {} }))

import MeshViewer from '../MeshViewer.vue'

/** A file whose bytes arrive when the returned function is called. */
function heldBlob() {
  let arrive = () => {}
  const bytes = new Promise<ArrayBuffer>((resolve) => (arrive = () => resolve(new ArrayBuffer(8))))
  const blob = new Blob()
  blob.arrayBuffer = () => bytes
  return { blob, arrive: () => arrive() }
}

describe('MeshViewer', () => {
  afterEach(() => {
    rendererCreated.mockClear()
  })

  it('creates a renderer once the file is here', async () => {
    const { blob, arrive } = heldBlob()
    const wrapper = mountWithApp(MeshViewer, { props: { blob } })
    arrive()
    await vi.waitFor(() => expect(rendererCreated).toHaveBeenCalledTimes(1))
    wrapper.unmount()
  })

  it('creates no renderer when it is unmounted while loading', async () => {
    const { blob, arrive } = heldBlob()
    const wrapper = mountWithApp(MeshViewer, { props: { blob } })
    wrapper.unmount()
    arrive()
    await new Promise((resolve) => setTimeout(resolve, 50))
    await flushPromises()
    expect(rendererCreated).not.toHaveBeenCalled()
  })
})
