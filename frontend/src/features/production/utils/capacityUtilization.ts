import type { MachineCapacityDayResponse } from '../types/scheduleBoardResponse'

export function utilizationClass(day: MachineCapacityDayResponse | undefined): string {
  if (!day || day.available_minutes === 0) return ''
  return loadClass(day.booked_minutes, day.available_minutes)
}

// The same colours for any demand against what is available, the crew load's
// people minutes included. Demand with nothing available is over.
export function loadClass(demand: number, available: number): string {
  if (available === 0) return demand > 0 ? 'utilization-over' : ''
  const ratio = demand / available
  if (ratio > 1) return 'utilization-over'
  if (ratio >= 0.7) return 'utilization-high'
  return 'utilization-normal'
}

// The fallback covers days without a capacity row.
export function overbookedMinutes(day: MachineCapacityDayResponse | undefined): number {
  return day?.overbooked_minutes ?? 0
}
