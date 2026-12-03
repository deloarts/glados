import { webApi } from '@/core/api/webRequest'
import type { Schemas } from '@/core/api/generated'

export type ProjectTimeAgainstSoldResponse = Schemas['ProjectTimeAgainstSoldResponse']

// The booked minutes of a project's completed orders, fabrication and
// inspection apart, against the minutes sold for each.
export async function getProjectTimeAgainstSold(
  projectId: number,
): Promise<ProjectTimeAgainstSoldResponse> {
  return webApi.get('/learned-estimates/projects/{project_id}', {
    path: { project_id: projectId },
  }) as Promise<ProjectTimeAgainstSoldResponse>
}
