import { webApi } from '@/core/api/webRequest'
import type { Schemas } from '@/core/api/generated'

export type ProjectCostResponse = Schemas['ProjectCostResult']

// What the in-house work on a project cost so far. Needs read:costs.
export async function getProjectCost(projectId: number): Promise<ProjectCostResponse> {
  return webApi.get('/production-costs/projects/{project_id}', {
    path: { project_id: projectId },
  })
}
