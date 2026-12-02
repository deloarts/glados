import type { Schemas } from '@/core/api/generated'

export type ProjectStatus = Schemas['ProjectStatus']

// The web read of a project: the shared fields plus its edit version, the
// status moves and delete the reading user may take now, and its live work.
// The QA time budget is optional here, so a read built before it existed
// still passes as a project.
export type ProjectResponse = Omit<Schemas['ProjectWebResponse'], 'qa_time_budget'> & {
  qa_time_budget?: number | null
}

export type ProjectLiveWork = Schemas['ProjectLiveWorkResponse']

export type ProjectCostBySupplier = Schemas['ProjectCostBySupplier']

export type ProjectSummaryResponse = Schemas['ProjectSummaryResponse']
