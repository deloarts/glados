// The promise of a lot or a project, shown by the lot pages and the project
// overview alike: its colour tag, the colours in order, their severities and icons.
export { default as PromiseStatusTag } from './PromiseStatusTag.vue'
export { PROMISE_STATUSES, promiseBasisKey, promiseStatusIcon, promiseStatusSeverity } from './promiseStatus'
export type {
  LotPromiseResponse,
  ProjectPromiseResponse,
  PromiseReason,
  PromiseStatus,
} from './promiseTypes'
