import type { Schemas } from '@/core/api/generated'
import type { MadeItemDemandResponse } from '@/features/made-items'

export type MeetingTodoSourceResponse = Schemas['MeetingTodoSourceResponse']

export type TodoLotSourceResponse = Schemas['TodoLotSourceResponse']

// The made demands are refined to the role unions of their own list type, as
// getMadeItemDemands refines them.
export type TodoSourcesResponse = Omit<Schemas['TodoSourcesResponse'], 'made_demands'> & {
  made_demands: MadeItemDemandResponse[]
}
