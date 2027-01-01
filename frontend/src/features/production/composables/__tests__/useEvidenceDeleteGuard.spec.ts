import { AxiosError, type AxiosResponse } from 'axios'
import { describe, expect, it } from 'vitest'
import { defineComponent, h } from 'vue'

import { mountWithApp } from '@/test-utils/mountWithApp'
import { makeProductionOrderResponse } from '@/test-utils/factories'
import { useEvidenceDeleteGuard } from '../useEvidenceDeleteGuard'

import type {
  ProductionOrderCompletionResponse,
  ProductionOrderFile,
} from '../../types/productionOrdersResponse'

const LAST_REPORT = /only measurement report of a booked inspection/

function guard(booked: number[], reports: number, requiresEvidence = true) {
  const completions = booked.map((quantity) => ({ quantity }) as ProductionOrderCompletionResponse)
  let result!: ReturnType<typeof useEvidenceDeleteGuard>
  mountWithApp(
    defineComponent({
      setup() {
        result = useEvidenceDeleteGuard({
          order: () => makeProductionOrderResponse({ completions }),
          requiresEvidence: () => requiresEvidence,
          files: () => Array.from({ length: reports }, () => ({}) as ProductionOrderFile),
        })
        return () => h('div')
      },
    }),
  )
  return result
}

function refused(code: string): AxiosError {
  const error = new AxiosError('Conflict')
  error.response = { status: 409, data: { detail: 'English detail', code } } as AxiosResponse
  return error
}

describe('useEvidenceDeleteGuard', () => {
  it('locks the only report of a booked inspection', () => {
    expect(guard([4], 1).deleteLock()).toMatch(LAST_REPORT)
  })

  it('leaves every other report free', () => {
    expect(guard([4], 2).deleteLock()).toBe('')
    expect(guard([], 1).deleteLock()).toBe('')
    expect(guard([4, -4], 1).deleteLock()).toBe('')
    expect(guard([4], 1, false).deleteLock()).toBe('')
  })

  it('translates the refusal and leaves unknown errors to the server text', () => {
    const { deleteErrorText } = guard([4], 2)
    expect(deleteErrorText(refused('LastMeasurementReportError'))).toMatch(LAST_REPORT)
    expect(deleteErrorText(refused('SomeOtherError'))).toBeNull()
  })
})
