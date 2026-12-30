import { AxiosError, type AxiosResponse } from 'axios'
import { describe, expect, it } from 'vitest'

import { productionErrorKey } from '../productionErrors'

function answered(code: string): AxiosError {
  const error = new AxiosError('Conflict')
  error.response = { status: 409, data: { detail: 'English detail', code } } as AxiosResponse
  return error
}

describe('productionErrorKey', () => {
  it('names the translation of a lot on hold', () => {
    expect(productionErrorKey(answered('LotOnHoldError'))).toBe('production.errors.lotOnHold')
  })

  it.each([
    ['InspectionPermissionRequiredError', 'production.errors.inspectionPermission'],
    ['InspectionMethodLockedError', 'production.errors.inspectionMethodLocked'],
    ['LastMeasurementReportError', 'production.errors.lastMeasurementReport'],
    ['MachinePoolArchivedError', 'production.errors.poolArchived'],
    ['ProductionMachineArchivedError', 'production.errors.machineArchived'],
  ])('names the translation of %s', (code, key) => {
    expect(productionErrorKey(answered(code))).toBe(key)
  })

  it('leaves other codes and other errors to the detail', () => {
    expect(productionErrorKey(answered('SomeOtherError'))).toBeNull()
    expect(productionErrorKey(new Error('boom'))).toBeNull()
  })
})
