import { describe, it, expect, vi, beforeEach } from 'vitest'
import { defineComponent, nextTick } from 'vue'
import { createPinia, setActivePinia } from 'pinia'

import { mountWithApp } from '@/test-utils/mountWithApp'

import { useAutoPlanDraftNotice } from '../useAutoPlanDraftNotice'
import { useAutoPlanRunStore } from '../../stores/autoPlanRunStore'

import type { AutoPlanResponse } from '../../types/scheduleBoardResponse'

const toastInfo = vi.fn<(summary: string) => void>()
vi.mock('@/core/composables/useAppToast', () => ({
  useAppToast: () => ({ info: (summary: string) => toastInfo(summary) }),
}))

const Host = defineComponent({
  setup() {
    useAutoPlanDraftNotice()
    return () => null
  },
})

function mountHost() {
  const pinia = createPinia()
  setActivePinia(pinia)
  mountWithApp(Host, { pinia })
  return useAutoPlanRunStore()
}

const result = { draft: { id: 'draft-1' } } as unknown as AutoPlanResponse

describe('useAutoPlanDraftNotice', () => {
  beforeEach(() => {
    toastInfo.mockClear()
  })

  it('says the draft is ready when the run ends with no Auto-Plan dialog mounted', async () => {
    const store = mountHost()

    store.result = result
    await nextTick()

    expect(toastInfo).toHaveBeenCalledTimes(1)
  })

  it('stays quiet when a mounted dialog opens the review itself', async () => {
    const store = mountHost()
    store.dialogHosts = 1

    store.result = result
    await nextTick()

    expect(toastInfo).not.toHaveBeenCalled()
  })
})
