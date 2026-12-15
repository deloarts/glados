import { webApi } from '@/core/api/webRequest'

// Drops the user's draft; one that expired already is fine.
export async function discardAutoPlanDraft(draftId: string): Promise<void> {
  await webApi.delete('/production-schedule/auto-plan/drafts/{draft_id}', {
    path: { draft_id: draftId },
  })
}
