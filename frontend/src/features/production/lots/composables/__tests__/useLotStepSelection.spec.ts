import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { ref } from 'vue'

import { mountWithApp } from '@/test-utils/mountWithApp'
import { useProductionLotsSelectionStore } from '../../stores/productionLotsSelectionStore'
import { useLotStepSelection } from '../useLotStepSelection'

import type { ProductionMachineResponse } from '@/features/production-machines'
import type { LotSummaryResponse } from '../../../types/productionLotsResponse'

vi.mock('@/core/api', () => ({ default: { get: vi.fn<() => Promise<unknown>>() } }))

const inspectionStep = { id: 1, position_id: 4, role: 'inspection', position_kind: 'internal', actions: [] }

function inspectionLot(machineId: number | null): LotSummaryResponse {
  const order = { id: 9, status: 'queued', machine_id: machineId, machine_pool_id: null, conflicts: [] }
  return {
    id: 1,
    steps: [inspectionStep],
    positions: [{ id: 4, production_orders: [order] }],
  } as unknown as LotSummaryResponse
}

function selection() {
  const pinia = createPinia()
  setActivePinia(pinia)
  let result!: ReturnType<typeof useLotStepSelection>
  mountWithApp(
    {
      setup() {
        result = useLotStepSelection(ref(false), ref(true))
        return () => null
      },
    },
    { pinia },
  )
  return { ...result, store: useProductionLotsSelectionStore() }
}

function clickable(lot: LotSummaryResponse, isQaMachine: boolean | null): boolean {
  const { isStepClickable, store } = selection()
  store.selectedMachine =
    isQaMachine === null
      ? null
      : ({ id: 7, is_qa_machine: isQaMachine, fabrication_method_ids: [1] } as ProductionMachineResponse)
  return isStepClickable(lot, lot.steps[0]!)
}

describe('useLotStepSelection', () => {
  beforeEach(() => vi.clearAllMocks())

  it('lets a QA machine take an inspection step whose order has no machine', () => {
    expect(clickable(inspectionLot(null), true)).toBe(true)
  })

  it('and not once the order has one', () => {
    expect(clickable(inspectionLot(3), true)).toBe(false)
  })

  it('and not for a fabrication machine or without a target', () => {
    expect(clickable(inspectionLot(null), false)).toBe(false)
    expect(clickable(inspectionLot(null), null)).toBe(false)
  })

  it('does not mark an inspection step red for a fabrication machine', () => {
    const { stepSeverity, store } = selection()
    store.selectedMachine = { id: 7, is_qa_machine: false } as ProductionMachineResponse
    const lot = inspectionLot(null)
    expect(stepSeverity(lot, lot.steps[0]!)).toBe('info')
  })
})
