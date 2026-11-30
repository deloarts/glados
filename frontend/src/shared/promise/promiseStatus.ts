import type { LotPromiseResponse, ProjectPromiseResponse, PromiseStatus } from './promiseTypes'

// The order the colours read in, worst first, for sorting and filters.
export const PROMISE_STATUSES: PromiseStatus[] = ['red', 'yellow', 'unknown', 'green', 'no_target']

export const promiseStatusSeverity: Record<PromiseStatus, string> = {
  green: 'success',
  yellow: 'warn',
  red: 'danger',
  unknown: 'secondary',
  no_target: 'secondary',
}

export const promiseStatusIcon: Record<PromiseStatus, string> = {
  green: 'mdi mdi-check-circle-outline',
  yellow: 'mdi mdi-alert-outline',
  red: 'mdi mdi-alert-octagon-outline',
  unknown: 'mdi mdi-help-circle-outline',
  no_target: 'mdi mdi-calendar-remove-outline',
}

type AnyPromise = LotPromiseResponse | ProjectPromiseResponse

// The note under the colour: the forecast rests on an assumed material date
// or on the promise's own estimates. An assumed date is named first, since
// it is the one a planner can usually fix.
export function promiseBasisKey(promise: AnyPromise): string | null {
  if (promise.assumed) return 'production.promise.basis.assumed'
  if (promise.estimated) return 'production.promise.basis.estimated'
  return null
}
