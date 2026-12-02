import { webApi } from '@/core/api/webRequest'

import type {
  MachinePlanningRequest,
  MachinePlanningResponse,
} from '../types/machinePlanningResponse'

export async function setMachinePlanning(
  machineId: number,
  payload: MachinePlanningRequest,
): Promise<MachinePlanningResponse> {
  return webApi.put('/production-machines/{machine_id}/planning', {
    path: { machine_id: machineId },
    body: payload,
  })
}
