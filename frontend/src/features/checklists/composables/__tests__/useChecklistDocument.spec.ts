import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import type { VueWrapper } from '@vue/test-utils'
import { defineComponent, ref } from 'vue'

import { mountWithApp } from '@/test-utils/mountWithApp'
import type { ChecklistResponse, ChecklistUpdateRequest } from '../../types/checklist'

const getChecklist = vi.fn<(id: number) => Promise<ChecklistResponse>>()
const updateChecklist = vi.fn<(id: number, body: ChecklistUpdateRequest) => Promise<ChecklistResponse>>()
const releaseChecklist = vi.fn<(id: number) => Promise<ChecklistResponse>>()
vi.mock('../../api/getChecklist', () => ({ getChecklist: (id: number) => getChecklist(id) }))
vi.mock('../../api/getChecklistRevisions', () => ({ getChecklistRevisions: async () => [] }))
vi.mock('../../api/updateChecklist', () => ({
  updateChecklist: (id: number, body: ChecklistUpdateRequest) => updateChecklist(id, body),
}))
vi.mock('../../api/releaseChecklist', () => ({ releaseChecklist: (id: number) => releaseChecklist(id) }))

import { useChecklistDocument } from '../useChecklistDocument'
import type { ChecklistDocument } from '../useChecklistDocument'

const DOCUMENTS = 'assessment.documents'
const FUNCTIONS = 'assessment.circuitFunctions'

function stored(body: Partial<ChecklistUpdateRequest> = {}): ChecklistResponse {
  return {
    id: 7,
    type: 'hydraulics',
    header: body.header ?? {},
    answers: body.answers ?? {},
    remarks: body.remarks ?? {},
    creator_id: 1,
    is_latest: true,
    read_only: false,
    released_at: null,
    invalid_at: null,
    locked_by_id: null,
  } as unknown as ChecklistResponse
}

let wrapper: VueWrapper | null = null

async function openChecklist(): Promise<ChecklistDocument> {
  let doc: ChecklistDocument | null = null
  wrapper = mountWithApp(
    defineComponent({
      setup() {
        doc = useChecklistDocument(ref(7))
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
  updateChecklist.mockImplementationOnce(
    (_id, body) => new Promise((resolve) => (answer = () => resolve(stored(body)))),
  )
  return () => answer()
}

describe('useChecklistDocument save', () => {
  beforeEach(() => {
    getChecklist.mockResolvedValue(stored())
    updateChecklist.mockImplementation(async (_id, body) => stored(body))
    releaseChecklist.mockResolvedValue({ ...stored(), read_only: true, released_at: '2026-11-06T08:00:00Z' })
  })

  afterEach(() => {
    wrapper?.unmount()
    vi.clearAllMocks()
  })

  it('takes the saved copy when nothing changed meanwhile', async () => {
    const doc = await openChecklist()
    doc.setAnswer(DOCUMENTS, 'yes')
    await doc.save()

    expect(doc.answers.value).toEqual({ [DOCUMENTS]: 'yes' })
    expect(doc.dirty.value).toBe(false)
  })

  it('keeps an answer given while the save runs and stays dirty', async () => {
    const doc = await openChecklist()
    doc.setAnswer(DOCUMENTS, 'yes')
    const answer = holdSave()
    const saving = doc.save()
    await flushPromises()
    doc.setAnswer(FUNCTIONS, 'no')
    answer()
    await saving

    expect(doc.answers.value).toEqual({ [DOCUMENTS]: 'yes', [FUNCTIONS]: 'no' })
    expect(doc.dirty.value).toBe(true)

    await doc.save()
    expect(updateChecklist).toHaveBeenLastCalledWith(
      7,
      expect.objectContaining({ answers: { [DOCUMENTS]: 'yes', [FUNCTIONS]: 'no' } }),
    )
    expect(doc.dirty.value).toBe(false)
  })

  it('keeps a header field typed while the save runs', async () => {
    const doc = await openChecklist()
    doc.setAnswer(DOCUMENTS, 'yes')
    const answer = holdSave()
    const saving = doc.save()
    await flushPromises()
    doc.header.assessedBy = 'Anna Generic'
    answer()
    await saving

    expect(doc.header.assessedBy).toBe('Anna Generic')
    expect(doc.dirty.value).toBe(true)
  })

  it('saves again before a release when the form moved on', async () => {
    const doc = await openChecklist()
    doc.setAnswer(DOCUMENTS, 'yes')
    const answer = holdSave()
    const releasing = doc.release()
    await flushPromises()
    doc.setRemark(DOCUMENTS, 'Checked')
    answer()
    await releasing

    expect(updateChecklist).toHaveBeenCalledTimes(2)
    expect(updateChecklist).toHaveBeenLastCalledWith(7, expect.objectContaining({ remarks: { [DOCUMENTS]: 'Checked' } }))
    expect(releaseChecklist).toHaveBeenCalledTimes(1)
  })
})
