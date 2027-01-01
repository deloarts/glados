import { webApi } from '@/core/api/webRequest'

import type {
  CostRateCreateRequest,
  CostRateKind,
  CostRateResponse,
  CostRateUpdateRequest,
  CurrentCostRatesResponse,
} from '../types/costRateResponse'

// The rates of one machine or kind of labour, newest start first.
export async function getCostRates(
  kind: CostRateKind,
  machineId: number | null,
): Promise<CostRateResponse[]> {
  return webApi.get('/cost-rates/', {
    query: { kind, machine_id: machineId ?? undefined },
  })
}

// What an hour of every machine and kind of labour costs today.
export async function getCurrentCostRates(): Promise<CurrentCostRatesResponse> {
  return webApi.get('/cost-rates/current')
}

export async function createCostRate(payload: CostRateCreateRequest): Promise<CostRateResponse> {
  return webApi.post('/cost-rates/', { body: payload })
}

export async function updateCostRate(
  rateId: number,
  payload: CostRateUpdateRequest,
): Promise<CostRateResponse> {
  return webApi.put('/cost-rates/{rate_id}', { path: { rate_id: rateId }, body: payload })
}

export async function deleteCostRate(rateId: number): Promise<void> {
  await webApi.delete('/cost-rates/{rate_id}', { path: { rate_id: rateId } })
}
