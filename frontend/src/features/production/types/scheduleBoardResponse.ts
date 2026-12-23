import type { Schemas } from '@/core/api/generated'

export type ScheduleBoardOrderResponse = Schemas['ScheduleBoardOrderResponse']

export type MachineCapacityDayResponse = Schemas['MachineCapacityDayResponse']

export type ScheduleBoardMachineResponse = Schemas['ScheduleBoardMachineResponse']

// Summed across the pool's members. Their figures already include floating
// pool orders, so this is committed plus provisional load.
export type ScheduleBoardPoolResult = Schemas['ScheduleBoardPoolResponse']

// The crew load is optional here, though the backend always sends it, so
// board fixtures written before it existed stay valid.
export type ScheduleBoardResponse = Omit<Schemas['ScheduleBoardResponse'], 'crew_load'> & {
  crew_load?: Schemas['CrewLoadResponse'] | null
}

// People's minutes against the work that needs them, per crew, shift and
// week; null while no crew exists.
export type CrewLoadResponse = Schemas['CrewLoadResponse']

export type CrewLoadWeekResponse = Schemas['CrewLoadWeekResponse']

// 'machines' resolves pool orders to a member machine. 'pools' never writes
// machine_id; the shop floor picks the machine when starting. See
// docs/reference/scheduling.md.
export type AutoPlanPlanningLevel = Schemas['AutoPlanRequest']['planning_level']

export type AutoPlanRequest = Schemas['AutoPlanRequest']

export type AutoPlanOrderDiffResponse = Schemas['AutoPlanOrderDiffResponse']

// An order the planner could not place at all, unlike ScheduleConflict.
// The label helpers fall back to a generic label for unknown reasons.
export type AutoPlanSkipReason = Schemas['AutoPlanSkipReason']

export type AutoPlanSkippedOrderResponse = Schemas['AutoPlanSkippedOrderResponse']

export type AutoPlanResponse = Schemas['AutoPlanResponse']

// A draft waiting for its review, and how it would change the promises of
// lots and projects.
export type AutoPlanDraftResponse = Schemas['AutoPlanDraftResponse']

export type PromiseChangeResponse = Schemas['PromiseChangeResponse']

export type AutoPlanConfirmResponse = Schemas['AutoPlanConfirmResponse']

// Hand-written, since the SSE progress event has no OpenAPI schema.
// eslint-disable-next-line no-restricted-syntax -- the SSE progress event has no OpenAPI schema
export interface AutoPlanProgressOrder {
  order_id: number
  production_order_number: string
  lot_number: string
  made_item_part_number: string
  placed: boolean
  before_machine_id: number | null
  after_machine_id: number | null
  before_machine_pool_id: number | null
  after_machine_pool_id: number | null
  // The skip reason of an unplaced order, as in the result's skipped list;
  // null when placed and for a skip the result does not list.
  reason?: string | null
}

export type AutoPlanProgressStage = NonNullable<Schemas['AutoPlanRunResponse']['stage']>

export interface AutoPlanProgressEvent {
  stage: AutoPlanProgressStage
  current: number | null
  total: number | null
  order: AutoPlanProgressOrder | null
}

export type AutoPlanRun = Schemas['AutoPlanRunResponse']

export type AutoPlanRunStatus = Schemas['AutoPlanRunStatusResponse']

// A committed order the draft shifts within its commitment or breaks.
export type CommitmentChangeResponse = Schemas['CommitmentChangeResponse']

// Where the floor's commitment stands per resource, and the extension.
export type CommitmentOverviewResponse = Schemas['CommitmentOverviewResponse']

export type ResourceCommitmentResponse = Schemas['ResourceCommitmentResponse']

export type CommitmentShiftResponse = Schemas['CommitmentShiftResponse']

export type ExtendCommitmentRequest = Schemas['ExtendCommitmentRequest']

export type ExtendCommitmentResponse = Schemas['ExtendCommitmentResponse']

// An open lot not yet released to the floor; ready when its material is in
// the house or dated on or before its forecast start.
export type ReleaseCandidateResponse = Schemas['ReleaseCandidateResponse']

export type ReleaseLotsRequest = Schemas['ReleaseLotsRequest']

export type ReleaseLotsResponse = Schemas['ReleaseLotsResponse']
