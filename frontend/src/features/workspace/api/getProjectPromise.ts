import { webApi } from '@/core/api/webRequest'

import type { ProjectPromiseResponse } from '@/shared/promise'

// The "all made parts ready" promise of a project, null before a schedule
// walk computed one.
export async function getProjectPromise(projectId: number): Promise<ProjectPromiseResponse | null> {
  return webApi.get('/production-promises/projects/{project_id}', {
    path: { project_id: projectId },
  }) as Promise<ProjectPromiseResponse | null>
}
