import { createMasterDataStore } from '@/shared/stores/createMasterDataStore'

import {
  archiveShift,
  createShift,
  getShifts,
  placeShift,
  restoreShift,
  updateShift,
} from '../api/shifts'

// The shift pickers of the people dialogs fetch their own list, so items is
// the management table's current page, in the hand-kept order.
export const useShiftsStore = createMasterDataStore('shifts', {
  api: {
    list: getShifts,
    create: createShift,
    update: updateShift,
    archive: archiveShift,
    restore: restoreShift,
    place: placeShift,
  },
  filters: {},
  tableOnly: true,
})
