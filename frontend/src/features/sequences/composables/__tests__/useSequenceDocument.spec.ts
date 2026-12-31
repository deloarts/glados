import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import type { VueWrapper } from '@vue/test-utils'
import { defineComponent, ref } from 'vue'

import { mountWithApp } from '@/test-utils/mountWithApp'
import type { SequenceResponse, SequenceStep } from '../../types/sequence'

type Body = { name: string; steps: SequenceStep[] }
const updateSequence = vi.fn<(id: number, body: Body) => Promise<SequenceResponse>>()
const releaseSequence = vi.fn<(id: number) => Promise<SequenceResponse>>()
vi.mock('../../api/sequencesApi', () => ({
  deleteSequence: vi.fn<() => Promise<void>>(),
  getSequence: async () => stored({ name: 'Load', steps: [] }),
  getSequenceRevisions: async () => [],
  lockSequence: vi.fn<() => Promise<void>>(),
  markSequenceInvalid: vi.fn<() => Promise<void>>(),
  releaseSequence: (id: number) => releaseSequence(id),
  reviseSequence: vi.fn<() => Promise<void>>(),
  unlockSequence: vi.fn<() => Promise<void>>(),
  updateSequence: (id: number, body: Body) => updateSequence(id, body),
}))
vi.mock('../../api/productApi', () => ({ getSequenceProduct: async () => null }))
vi.mock('../../api/productVariantsApi', () => ({ getProductVariants: async () => [] }))
vi.mock('@/features/product-devices', () => ({ getProductDevices: async () => [] }))

import { useSequenceDocument } from '../useSequenceDocument'
import type { SequenceDocument } from '../useSequenceDocument'

function stored(body: Body): SequenceResponse {
  return {
    ...body,
    id: 3,
    product_id: 9,
    creator_id: 1,
    is_latest: true,
    read_only: false,
    released_at: null,
    invalid_at: null,
    locked_by_id: null,
  } as unknown as SequenceResponse
}

const step = (key: string) => ({ key, description: key }) as unknown as SequenceStep

let wrapper: VueWrapper | null = null

async function openSequence(): Promise<SequenceDocument> {
  let doc: SequenceDocument | null = null
  wrapper = mountWithApp(
    defineComponent({
      setup() {
        doc = useSequenceDocument(ref(3))
        return () => null
      },
    }),
  )
  await flushPromises()
  return doc!
}

/** Holds the answer of the next save back until it is called. */
function holdSave(): () => void {
  let answer = () => {}
  updateSequence.mockImplementationOnce(
    (_id, body) => new Promise((resolve) => (answer = () => resolve(stored(body)))),
  )
  return () => answer()
}

describe('useSequenceDocument save', () => {
  beforeEach(() => {
    updateSequence.mockImplementation(async (_id, body) => stored(body))
    releaseSequence.mockResolvedValue(stored({ name: 'Load', steps: [] }))
  })

  afterEach(() => {
    wrapper?.unmount()
    vi.clearAllMocks()
  })

  it('takes the saved copy when nothing changed meanwhile', async () => {
    const doc = await openSequence()
    doc.name.value = '  Load parts '
    await doc.save()

    expect(doc.name.value).toBe('Load parts')
    expect(doc.dirty.value).toBe(false)
  })

  it('keeps a step added while the save runs and stays dirty', async () => {
    const doc = await openSequence()
    doc.steps.value = [step('a')]
    const answer = holdSave()
    const saving = doc.save()
    await flushPromises()
    doc.steps.value = [step('a'), step('b')]
    answer()
    await saving

    expect(doc.steps.value.map((s) => s.key)).toEqual(['a', 'b'])
    expect(doc.dirty.value).toBe(true)
  })

  it('saves again before a release when the form moved on', async () => {
    const doc = await openSequence()
    doc.steps.value = [step('a')]
    const answer = holdSave()
    const releasing = doc.release()
    await flushPromises()
    doc.name.value = 'Load parts'
    answer()
    await releasing

    expect(updateSequence).toHaveBeenCalledTimes(2)
    expect(updateSequence).toHaveBeenLastCalledWith(3, expect.objectContaining({ name: 'Load parts' }))
    expect(releaseSequence).toHaveBeenCalledTimes(1)
  })
})
