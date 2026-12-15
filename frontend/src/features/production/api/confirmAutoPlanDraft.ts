import { webApi } from '@/core/api/webRequest'

import type { AutoPlanConfirmResponse } from '../types/scheduleBoardResponse'

// Writes the user's draft. When a queue of the draft changed meanwhile the
// backend writes nothing and answers 409 AutoPlanDraftStaleError.
export async function confirmAutoPlanDraft(draftId: string): Promise<AutoPlanConfirmResponse> {
  return webApi.post('/production-schedule/auto-plan/drafts/{draft_id}/confirm', {
    path: { draft_id: draftId },
  })
}
