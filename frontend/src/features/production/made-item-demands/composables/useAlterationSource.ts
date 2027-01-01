import { ref } from 'vue'

import { getMadeItems, useMadeItemsStore } from '@/features/made-items'
import type { MadeItemDemandResponse, MadeItemResponse } from '@/features/made-items'

/**
 * The item a rework demand starts from, read when the demand is opened. An
 * archived item is read too. While the stored item could not be read, its id
 * is sent back unchanged, so the rest of the demand can still be saved.
 */
export function useAlterationSource() {
  const madeItemsStore = useMadeItemsStore()
  const unreadId = ref<number | null>(null)

  async function load(demand: MadeItemDemandResponse): Promise<MadeItemResponse | null> {
    const id = demand.is_alteration ? (demand.alteration_of_made_item_id ?? null) : null
    unreadId.value = id
    if (id === null) return null
    const item =
      madeItemsStore.getById(id) ??
      (await getMadeItems({ id, limit: 1, include_archived: true })).items[0]
    if (item && unreadId.value === id) unreadId.value = null
    return item ?? null
  }

  /** The id to save for the item picked in the form. */
  const idFor = (picked: MadeItemResponse | null): number | null => picked?.id ?? unreadId.value

  return { load, idFor }
}
