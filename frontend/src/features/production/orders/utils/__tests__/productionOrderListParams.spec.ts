import { describe, it, expect } from 'vitest'

import {
  buildProductionOrderFilterParams,
  buildProductionOrderListParams,
  type ProductionOrderListFilterState,
} from '../productionOrderListParams'

function state(overrides: Partial<ProductionOrderListFilterState> = {}): ProductionOrderListFilterState {
  return {
    search: '',
    showCompleted: false,
    showCanceled: false,
    lateDelivery: false,
    lateCommitted: false,
    hideNotReady: false,
    inspectionsOnly: false,
    statuses: [],
    priorities: [],
    machineIds: [],
    machinePoolIds: [],
    orderNumber: '',
    lotNumber: '',
    projectNumber: '',
    customer: '',
    itemPartNumber: '',
    itemArticleName: '',
    readyStates: [],
    quantityMin: null,
    quantityMax: null,
    fabricationMethodIds: [],
    inspectionMethodIds: [],
    estimatedMinutesMin: null,
    estimatedMinutesMax: null,
    plannedStartFrom: null,
    plannedStartTo: null,
    plannedEndFrom: null,
    plannedEndTo: null,
    material: '',
    sourceDimension: '',
    sourceType: '',
    note: '',
    groupBy: null,
    ...overrides,
  }
}

const PAGE = { skip: 25, limit: 25 }

describe('buildProductionOrderFilterParams', () => {
  it('asks for the open orders only, with every empty filter left out', () => {
    expect(buildProductionOrderFilterParams(state())).toEqual({
      statuses: ['queued', 'in_progress', 'paused'],
    })
  })

  it('adds the finished statuses the toggles show, and lets a picked status win', () => {
    expect(
      buildProductionOrderFilterParams(state({ showCompleted: true, showCanceled: true })).statuses,
    ).toEqual(['queued', 'in_progress', 'paused', 'completed', 'canceled'])
    expect(
      buildProductionOrderFilterParams(state({ showCompleted: true, statuses: ['paused'] })).statuses,
    ).toEqual(['paused'])
  })

  it('asks for one kind of late alone', () => {
    const kinds = (overrides: Partial<ProductionOrderListFilterState>) =>
      buildProductionOrderFilterParams(state(overrides)).late_kinds

    expect(kinds({ lateDelivery: true })).toEqual(['delivery'])
    expect(kinds({ lateCommitted: true })).toEqual(['committed_day'])
  })

  it('maps every filter onto its wire name', () => {
    const params = buildProductionOrderFilterParams(
      state({
        search: 'shaft',
        lateDelivery: true,
        lateCommitted: true,
        hideNotReady: true,
        inspectionsOnly: true,
        priorities: ['high'],
        machineIds: [3],
        machinePoolIds: [4],
        orderNumber: 'PO-1',
        lotNumber: 'L-1',
        projectNumber: 'P-1',
        customer: 'Acme',
        itemPartNumber: 'TN-1',
        itemArticleName: 'Shaft',
        readyStates: ['not_ready'],
        quantityMin: 2,
        quantityMax: 0,
        fabricationMethodIds: [5],
        inspectionMethodIds: [6],
        estimatedMinutesMin: 30,
        estimatedMinutesMax: null,
        plannedStartFrom: new Date(2026, 6, 1),
        plannedStartTo: new Date(2026, 6, 31),
        plannedEndFrom: new Date(2026, 7, 1),
        plannedEndTo: new Date(2026, 7, 2),
        material: 'S235',
        sourceDimension: '20x20',
        sourceType: 'Flat',
        note: 'Deburr',
      }),
    )

    expect(params).toEqual({
      statuses: ['queued', 'in_progress', 'paused'],
      search: 'shaft',
      late_kinds: ['delivery', 'committed_day'],
      hide_not_ready: true,
      step_role: 'inspection',
      priorities: ['high'],
      machine_ids: [3],
      machine_pool_ids: [4],
      order_number: 'PO-1',
      lot_number: 'L-1',
      project_number: 'P-1',
      customer: 'Acme',
      item_part_number: 'TN-1',
      item_article_name: 'Shaft',
      ready_states: ['not_ready'],
      quantity_min: 2,
      // Zero is a bound, not an empty filter.
      quantity_max: 0,
      step_fabrication_method_ids: [5],
      step_inspection_method_ids: [6],
      estimated_minutes_min: 30,
      planned_start_from: '2026-07-01',
      planned_start_to: '2026-07-31',
      planned_end_from: '2026-08-01',
      planned_end_to: '2026-08-02',
      material: 'S235',
      source_dimension: '20x20',
      source_type: 'Flat',
      note: 'Deburr',
    })
  })
})

describe('buildProductionOrderListParams', () => {
  it('sorts the late orders first unless a sort is picked', () => {
    const unsorted = buildProductionOrderListParams({ ...state(), sortBy: null, sortDir: 'asc' }, PAGE)
    const sorted = buildProductionOrderListParams(
      { ...state(), sortBy: 'planned_start', sortDir: 'desc' },
      PAGE,
    )

    expect(unsorted).toMatchObject({ order_by: 'late', skip: 25, limit: 25 })
    expect(unsorted.order_dir).toBeUndefined()
    expect(sorted).toMatchObject({ order_by: 'planned_start', order_dir: 'desc' })
  })

  it('groups day, week and month by the planned start on the server', () => {
    for (const groupBy of ['day', 'week', 'month'] as const) {
      const params = buildProductionOrderListParams(
        { ...state({ groupBy }), sortBy: null, sortDir: 'asc' },
        PAGE,
      )
      expect(params.group_by).toBe('planned')
    }
    expect(
      buildProductionOrderListParams({ ...state({ groupBy: 'customer' }), sortBy: null, sortDir: 'asc' }, PAGE)
        .group_by,
    ).toBe('customer')
  })
})
