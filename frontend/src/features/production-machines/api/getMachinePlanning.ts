import { webApi } from '@/core/api/webRequest'

import type { MachinePlanningResponse } from '../types/machinePlanningResponse'

// A machine without a stored row reads as the defaults.
export async function getMachinePlanning(machineId: number): Promise<MachinePlanningResponse> {
  return webApi.get('/production-machines/{machine_id}/planning', {
    path: { machine_id: machineId },
  })
}
