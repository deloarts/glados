import type { Schemas } from '@/core/api/generated'

export type CostRateResponse = Schemas['CostRateResponse']

export type CostRateKind = CostRateResponse['kind']

export type CostRateCreateRequest = Schemas['CostRateCreateRequest']

export type CostRateUpdateRequest = Schemas['CostRateUpdateRequest']

export type CurrentCostRatesResponse = Schemas['CurrentCostRatesResponse']

export type MachineHourlyCostResponse = Schemas['MachineHourlyCostResponse']
