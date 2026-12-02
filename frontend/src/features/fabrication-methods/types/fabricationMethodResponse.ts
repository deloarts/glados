import type { Schemas } from '@/core/api/generated'

/**
 * The web response adds lead_time_days, wait_after_minutes and
 * persons_required, which stay off the frozen PAT contract. persons_required
 * is optional here, though the backend always sends it, so fixtures written
 * before it existed stay valid; a missing value means one person.
 */
export type FabricationMethodResponse = Omit<
  Schemas['FabricationMethodWebResponse'],
  'persons_required'
> & { persons_required?: number }
