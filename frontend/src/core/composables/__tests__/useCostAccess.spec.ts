import { beforeEach, describe, expect, it } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

import { Permission } from '@/core/auth/permissions'
import { useCurrentUserStore } from '@/core/stores/currentUserStore'
import { userWithPermissions } from '@/test-utils/factories'
import { useCostAccess } from '../useCostAccess'

describe('useCostAccess', () => {
  beforeEach(() => setActivePinia(createPinia()))

  it.each([
    ['none', [], false, false],
    ['reading', [Permission.READ_COSTS], true, false],
    ['both', [Permission.READ_COSTS, Permission.WRITE_COSTS], true, true],
    ['writing alone, which opens nothing', [Permission.WRITE_COSTS], false, false],
  ])('grants access with %s', (_, permissions, read, write) => {
    useCurrentUserStore().user = userWithPermissions(permissions)

    const { canReadCosts, canWriteCosts } = useCostAccess()

    expect(canReadCosts.value).toBe(read)
    expect(canWriteCosts.value).toBe(write)
  })
})
