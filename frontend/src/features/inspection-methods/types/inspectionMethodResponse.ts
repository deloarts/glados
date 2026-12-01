import type { Schemas } from '@/core/api/generated'

// persons_required is optional here, though the backend always sends it, so
// fixtures written before it existed stay valid; a missing value means one.
export type InspectionMethodResponse = Omit<
  Schemas['InspectionMethodWebResponse'],
  'persons_required'
> & { persons_required?: number }
