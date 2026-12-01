import { createMasterDataStore } from '@/shared/stores/createMasterDataStore'

import { archiveCrew, createCrew, getCrews, placeCrew, restoreCrew, updateCrew } from '../api/crews'

// No other feature picks crews from this store, so items is the management
// table's current page, in the hand-kept order.
export const useCrewsStore = createMasterDataStore('crews', {
  api: {
    list: getCrews,
    create: createCrew,
    update: updateCrew,
    archive: archiveCrew,
    restore: restoreCrew,
    place: placeCrew,
  },
  filters: {
    member_id: 'equals',
  },
  tableOnly: true,
})
