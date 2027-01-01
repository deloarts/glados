import { describe, it, expect, afterEach } from 'vitest'

import {
  conflictLabelKey,
  conflictSeverity,
  conflictTooltipKey,
  orderConflicts,
  ordersToRoute,
  ordersWithoutMachine,
} from '../productionOrderConflicts'
import { i18n } from '@/core/i18n'

import type { ScheduleConflict } from '../../types/productionOrdersResponse'

// Kept as an explicit literal list, not derived from
// Object.keys(conflictSeverity): conflictSeverity is typed
// Record<ScheduleConflict, string>, so TypeScript already fails the build
// if a new union member is missing there. This list makes a missing entry
// fail loudly at plain `vitest run` time too, and is also what pins the
// severity/label expectations below to a real ScheduleConflict, not a typo.
const ALL_CONFLICTS: ScheduleConflict[] = [
  'no_machine_assigned',
  'capability_mismatch',
  'uncategorized_step',
  'position_not_fully_queued',
  'waiting_on_predecessor',
  'waiting_on_material',
  'estimate_from_time_budget',
  'missing_time_estimate',
  'past_target_date',
  'external_date_before_predecessor',
  'machine_down',
]

describe('conflictSeverity', () => {
  it('has a severity for every ScheduleConflict', () => {
    for (const conflict of ALL_CONFLICTS) {
      expect(conflictSeverity[conflict]).toBeTruthy()
    }
  })

  it('flags waiting_on_material (no material at all) harder than waiting_on_predecessor (a mid-chain wait)', () => {
    expect(conflictSeverity.waiting_on_material).toBe('warn')
    expect(conflictSeverity.waiting_on_predecessor).toBe('info')
  })

  it('flags machine_down at the hardest severity, same as past_target_date', () => {
    expect(conflictSeverity.machine_down).toBe('danger')
  })
})

describe('conflictLabelKey / conflictTooltipKey', () => {
  it('builds the expected i18n key path for every ScheduleConflict', () => {
    for (const conflict of ALL_CONFLICTS) {
      expect(conflictLabelKey(conflict)).toBe(`productionQueue.conflicts.${conflict}`)
      expect(conflictTooltipKey(conflict)).toBe(`productionQueue.conflicts.${conflict}Tooltip`)
    }
  })

  describe('resolves to a real translation (not the raw key) in both locales', () => {
    afterEach(() => {
      i18n.global.locale.value = 'enGB'
    })

    it('en-GB', () => {
      i18n.global.locale.value = 'enGB'
      for (const conflict of ALL_CONFLICTS) {
        expect(i18n.global.t(conflictLabelKey(conflict))).not.toBe(conflictLabelKey(conflict))
        expect(i18n.global.t(conflictTooltipKey(conflict))).not.toBe(conflictTooltipKey(conflict))
      }
    })

    it('de-AT', () => {
      i18n.global.locale.value = 'deAT'
      for (const conflict of ALL_CONFLICTS) {
        expect(i18n.global.t(conflictLabelKey(conflict))).not.toBe(conflictLabelKey(conflict))
        expect(i18n.global.t(conflictTooltipKey(conflict))).not.toBe(conflictTooltipKey(conflict))
      }
    })
  })
})

describe('ordersWithoutMachine', () => {
  it('returns only the orders flagged no_machine_assigned', () => {
    const unrouted = { id: 1, conflicts: ['no_machine_assigned'] }
    // A pool-queued order carries no such conflict: the pool is a planner
    // decision, not a missing machine.
    const poolQueued = { id: 2, conflicts: ['waiting_on_material'] }
    const routed = { id: 3, conflicts: [] }

    expect(ordersWithoutMachine({ production_orders: [unrouted, poolQueued, routed] })).toEqual([
      unrouted,
    ])
  })

  it('treats a missing position, order list or conflict list as none', () => {
    expect(ordersWithoutMachine(null)).toEqual([])
    expect(ordersWithoutMachine({ production_orders: null })).toEqual([])
    expect(ordersWithoutMachine({ production_orders: [{ conflicts: null }] })).toEqual([])
  })

  describe('orderConflicts', () => {
    it('adds the material wait when only the order reports it', () => {
      expect(
        orderConflicts({ conflicts: ['past_target_date'], waiting_on_raw_material: true }),
      ).toEqual(['past_target_date', 'waiting_on_material'])
    })

    it('keeps one material wait when both report it', () => {
      expect(
        orderConflicts({ conflicts: ['waiting_on_material'], waiting_on_raw_material: true }),
      ).toEqual(['waiting_on_material'])
    })

    it('leaves the conflicts alone without a material wait', () => {
      expect(orderConflicts({ conflicts: null, waiting_on_raw_material: false })).toEqual([])
    })
  })
})

describe('ordersToRoute', () => {
  const open = { machine_id: null, machine_pool_id: null, status: 'queued' as const, conflicts: [] }
  const inspection = [{ role: 'inspection' }]

  it('returns the orders that wait for a machine', () => {
    const waiting = { ...open, id: 1, conflicts: ['no_machine_assigned'] }
    const position = { steps: [{ role: 'fabrication' }], production_orders: [waiting, { ...open, id: 2 }] }
    expect(ordersToRoute(position)).toEqual([waiting])
  })

  it('returns the inspection orders without machine and pool that are not running', () => {
    const queued = { ...open, id: 1 }
    const paused = { ...open, id: 2, status: 'paused' as const }
    const position = {
      steps: inspection,
      production_orders: [
        queued,
        paused,
        { ...open, id: 3, status: 'in_progress' as const },
        { ...open, id: 4, status: 'completed' as const },
        { ...open, id: 5, machine_id: 8 },
        { ...open, id: 6, machine_pool_id: 9 },
      ],
    }
    expect(ordersToRoute(position)).toEqual([queued, paused])
  })

  it('returns nothing without a position', () => {
    expect(ordersToRoute(undefined)).toEqual([])
  })
})
