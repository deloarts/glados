import { beforeEach, describe, expect, it } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

import { useCurrentUserStore } from '@/core/stores/currentUserStore'
import { userWithPermissions } from '@/test-utils/factories'
import { useDesignatedEditRights } from '../useDesignatedEditRights'

function rightsWith(permissions: string[]) {
  const user = userWithPermissions(permissions)
  useCurrentUserStore().user = user
  return { canEdit: useDesignatedEditRights().canEdit, own: user.id }
}

describe('useDesignatedEditRights', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it('lets a project manager edit every record', () => {
    const { canEdit, own } = rightsWith(['manage:projects'])
    expect(canEdit({ designated_user_id: own + 1 })).toBe(true)
    expect(canEdit({ designated_user_id: null })).toBe(true)
  })

  it('lets the designated user edit without any permission', () => {
    const { canEdit, own } = rightsWith([])
    expect(canEdit({ designated_user_id: own })).toBe(true)
  })

  it('refuses someone who is not designated, also with Write Projects', () => {
    const { canEdit, own } = rightsWith(['write:projects'])
    expect(canEdit({ designated_user_id: own + 1 })).toBe(false)
    expect(canEdit({ designated_user_id: null })).toBe(false)
  })

  it('refuses while there is no record or nobody is signed in', () => {
    expect(rightsWith(['manage:projects']).canEdit(null)).toBe(false)
    useCurrentUserStore().user = null
    expect(useDesignatedEditRights().canEdit({ designated_user_id: 1 })).toBe(false)
  })
})
