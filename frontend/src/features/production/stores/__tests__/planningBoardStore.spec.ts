import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

import { addDays, toDateKey, todayStart } from '@/core/utils/dates'
import { bumpFetchEpoch } from '@/core/composables/useSequencedFetch'

import type { CommitmentOverviewResponse, ScheduleBoardResponse } from '../../types/scheduleBoardResponse'

const getScheduleBoardMock =
  vi.fn<(params: { date_from: string; date_to: string }) => Promise<ScheduleBoardResponse>>()
const getCommitmentOverviewMock = vi.fn<() => Promise<CommitmentOverviewResponse>>()

vi.mock('../../planning/api/getScheduleBoard', () => ({
  getScheduleBoard: (params: { date_from: string; date_to: string }) => getScheduleBoardMock(params),
}))
vi.mock('../../api/getCommitmentOverview', () => ({
  getCommitmentOverview: () => getCommitmentOverviewMock(),
}))

import { defaultPlanningRange, usePlanningBoardStore } from '../planningBoardStore'

function makeBoard(stale_since: string | null = null): ScheduleBoardResponse {
  return { machines: [], pools: [], unassigned: [], stale_since, crew_load: null, engine_failed: false }
}

const OVERVIEW = { horizon_working_days: 5 } as unknown as CommitmentOverviewResponse

describe('planningBoardStore', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    getScheduleBoardMock.mockReset()
    getCommitmentOverviewMock.mockReset()
    getCommitmentOverviewMock.mockResolvedValue(OVERVIEW)
  })

  afterEach(() => {
    localStorage.clear()
  })

  it('reads four weeks from today by default and keeps the board with its range', async () => {
    getScheduleBoardMock.mockResolvedValue(makeBoard())
    const store = usePlanningBoardStore()

    await store.load()

    const from = todayStart()
    const range = { from: toDateKey(from), to: toDateKey(addDays(from, 27)) }
    expect(defaultPlanningRange()).toEqual(range)
    expect(getScheduleBoardMock).toHaveBeenCalledWith({ date_from: range.from, date_to: range.to })
    expect(store.board).toEqual(makeBoard())
    expect(store.overview).toEqual(OVERVIEW)
    expect(store.loadedRange).toEqual(range)
  })

  it('keeps nothing from a load that a logout overtook', async () => {
    let answer!: (board: ScheduleBoardResponse) => void
    getScheduleBoardMock.mockReturnValue(new Promise((resolve) => (answer = resolve)))
    const store = usePlanningBoardStore()

    const pending = store.load()
    bumpFetchEpoch()
    answer(makeBoard())
    await pending

    expect(store.board).toBeNull()
  })

  it('keeps a load that lands before a newer one, and drops it when the newer one landed first', async () => {
    const answers: ((board: ScheduleBoardResponse) => void)[] = []
    getScheduleBoardMock.mockImplementation(() => new Promise((resolve) => answers.push(resolve)))
    const store = usePlanningBoardStore()

    const first = store.load()
    const second = store.load()
    const third = store.load()
    answers[0]!(makeBoard('first'))
    await first

    expect(store.board).toEqual(makeBoard('first'))

    answers[2]!(makeBoard('third'))
    answers[1]!(makeBoard('second'))
    await Promise.all([second, third])

    expect(store.board).toEqual(makeBoard('third'))
  })

  it('rejects with the error of a failed load', async () => {
    const failure = new Error('board down')
    getScheduleBoardMock.mockRejectedValue(failure)
    const store = usePlanningBoardStore()

    await expect(store.load()).rejects.toBe(failure)
  })

  it('treats picking the default range as no pick, and reports whether the pick changed', () => {
    const store = usePlanningBoardStore()
    const later = { from: '2030-01-07', to: '2030-02-03' }

    expect(store.pickRange(defaultPlanningRange())).toBe(false)
    expect(store.pickRange(later)).toBe(true)
    expect(store.pickRange({ ...later })).toBe(false)
    expect(store.hasActiveFilters).toBe(true)
    expect(store.pickRange(defaultPlanningRange())).toBe(true)
    expect(store.pickedRange).toBeNull()
  })

  it('remembers the hidden lanes on the device, and Clear shows them all', async () => {
    const store = usePlanningBoardStore()

    store.hiddenLanes = ['manual']
    await Promise.resolve()
    expect(localStorage.getItem('glados.planningBoard.hiddenLanes.v1')).toBe('["manual"]')

    store.clearViews()
    expect(store.hiddenLanes).toEqual([])
    expect(store.hasActiveFilters).toBe(false)
  })
})
