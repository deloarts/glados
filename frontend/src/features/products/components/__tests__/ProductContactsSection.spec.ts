import { describe, expect, it } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

import { useCurrentUserStore } from '@/core/stores/currentUserStore'
import { userWithPermissions } from '@/test-utils/factories'
import { mountWithApp } from '@/test-utils/mountWithApp'
import type { ProductResponse } from '../../types/productResponse'

import ProductContactsSection from '../ProductContactsSection.vue'

function rights(permissions: string[], designatedUserId: number) {
  const pinia = createPinia()
  setActivePinia(pinia)
  useCurrentUserStore().user = userWithPermissions(permissions, { id: 1 })
  const wrapper = mountWithApp(ProductContactsSection, {
    pinia,
    props: { product: { id: 5, designated_user_id: designatedUserId } as ProductResponse },
    global: { stubs: { ContactLinksSection: { name: 'ContactLinksSection', props: ['canWrite', 'writeBlocked'], template: '<div />' } } },
  })
  const section = wrapper.findComponent({ name: 'ContactLinksSection' })
  const result = { canWrite: section.props('canWrite'), writeBlocked: section.props('writeBlocked') }
  wrapper.unmount()
  return result
}

describe('ProductContactsSection', () => {
  it('lets the designated user edit without Write Projects', () => {
    expect(rights([], 1)).toEqual({ canWrite: true, writeBlocked: '' })
  })

  it('names the rule to someone who is not designated', () => {
    expect(rights(['write:projects'], 2)).toEqual({
      canWrite: false,
      writeBlocked: 'Only the designated user or a project manager edits this product.',
    })
  })
})
