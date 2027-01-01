import { expect, it } from 'vitest'

import { resetAllStores } from '@/core/stores/resetOnLogout'
import { useLotDetail } from '../useLotDetail'

it('closes the lot dialog at sign-out', () => {
  const { lotId, visible, openLotDetail } = useLotDetail()
  openLotDetail(7)

  resetAllStores()

  expect(visible.value).toBe(false)
  expect(lotId.value).toBeNull()
})
