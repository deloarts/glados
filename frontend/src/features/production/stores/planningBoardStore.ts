import { computed, ref, watch } from 'vue'
import { defineStore } from 'pinia'

import { addDays, toDateKey, todayStart } from '@/core/utils/dates'
import { useSequencedFetch } from '@/core/composables/useSequencedFetch'
import { safeStorage } from '@/core/utils/safeStorage'
import { getScheduleBoard } from '../planning/api/getScheduleBoard'
import { getCommitmentOverview } from '../api/getCommitmentOverview'

import type { CommitmentOverviewResponse, ScheduleBoardResponse } from '../types/scheduleBoardResponse'

// The calendar days the board shows unless another range is picked.
const DEFAULT_DAYS = 28
// The lanes switched off in the views bar, a preference of the device.
const HIDDEN_LANES_KEY = 'glados.planningBoard.hiddenLanes.v1'

/** A range of days as YYYY-MM-DD, both ends included. */
export interface DayRange {
  from: string
  to: string
}

/** The default range: four weeks from today, read anew on every load. */
export function defaultPlanningRange(): DayRange {
  const from = todayStart()
  return { from: toDateKey(from), to: toDateKey(addDays(from, DEFAULT_DAYS - 1)) }
}

function readHiddenLanes(): string[] {
  try {
    const parsed: unknown = JSON.parse(safeStorage.get(HIDDEN_LANES_KEY) ?? '[]')
    return Array.isArray(parsed) ? parsed.filter((key): key is string => typeof key === 'string') : []
  } catch {
    return []
  }
}

/**
 * The planning board as last loaded, kept across visits, so a page shown
 * again draws the last board at once while a load brings it up to date. A
 * logout resets it with every other store.
 */
export const usePlanningBoardStore = defineStore('planningBoard', () => {
  const board = ref<ScheduleBoardResponse | null>(null)
  const overview = ref<CommitmentOverviewResponse | null>(null)
  // The range the board was read for.
  const loadedRange = ref<DayRange | null>(null)
  // The range picked in the views bar, null for the default.
  const pickedRange = ref<DayRange | null>(null)
  const hiddenLanes = ref<string[]>(readHiddenLanes())
  watch(hiddenLanes, (keys) => safeStorage.set(HIDDEN_LANES_KEY, JSON.stringify(keys)))

  // The failure of the latest load, kept so load() can rethrow it, since the
  // sequenced fetch swallows errors.
  let lastError: unknown = null
  const { run, failed } = useSequencedFetch(async (range: DayRange) => {
    try {
      return await Promise.all([
        getScheduleBoard({ date_from: range.from, date_to: range.to }),
        getCommitmentOverview(),
      ])
    } catch (e) {
      lastError = e
      throw e
    }
  })

  /**
   * Reads the board for the picked range. A load that a newer one or a
   * logout overtook keeps nothing; a failed latest load rejects.
   */
  async function load(): Promise<void> {
    const range = pickedRange.value ?? defaultPlanningRange()
    const result = await run(range)
    if (result) {
      board.value = result[0]
      overview.value = result[1]
      loadedRange.value = range
    } else if (failed.value) {
      throw lastError
    }
  }

  const hasActiveFilters = computed(() => hiddenLanes.value.length > 0 || pickedRange.value !== null)

  /** Picks a range, the default one clearing the pick. Returns whether it changed. */
  function pickRange(range: DayRange): boolean {
    const preset = defaultPlanningRange()
    const next = range.from === preset.from && range.to === preset.to ? null : range
    const current = pickedRange.value ?? preset
    if (next === null && pickedRange.value === null) return false
    if (next !== null && next.from === current.from && next.to === current.to) return false
    pickedRange.value = next
    return true
  }

  /** Shows every lane and the default range again. */
  function clearViews(): void {
    hiddenLanes.value = []
    pickedRange.value = null
  }

  return { board, overview, loadedRange, pickedRange, hiddenLanes, hasActiveFilters, load, pickRange, clearViews }
})
