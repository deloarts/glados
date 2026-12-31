import { getChangelog } from '@/shared/api/getChangelog'

import type { ChangelogEntry } from '@/shared/utils/changelog'

export async function getOrderChangelog(id: number): Promise<ChangelogEntry[]> {
  return getChangelog('/orders/{order_id}/changelog', { path: { order_id: id } })
}
