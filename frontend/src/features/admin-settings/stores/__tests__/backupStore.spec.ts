import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { flushPromises } from '@vue/test-utils'

import { makeArkRun, makeBackupOverview } from '@/test-utils/backupFactories'
import type { ArkRun, BackupConfig, BackupOverview } from '../../types/backupTypes'

const overviewMock = vi.fn<() => Promise<BackupOverview>>()
const runMock = vi.fn<(id: string) => Promise<ArkRun>>()
const startMock = vi.fn<(trigger: string) => Promise<ArkRun>>()
const configMock = vi.fn<(cmd: BackupConfig) => Promise<BackupConfig>>()

vi.mock('../../api/backupsApi', () => ({
  getBackupOverview: () => overviewMock(),
  getBackupRun: (id: string) => runMock(id),
  startBackupRun: (trigger: string) => startMock(trigger),
  updateBackupConfig: (cmd: BackupConfig) => configMock(cmd),
  acceptSourceShrink: vi.fn<() => Promise<void>>(),
}))

import { useBackupStore } from '../backupStore'

async function openStore() {
  const store = useBackupStore()
  store.open()
  await flushPromises()
  return store
}

describe('backupStore', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    for (const mock of [overviewMock, runMock, startMock, configMock]) mock.mockReset()
    overviewMock.mockResolvedValue(makeBackupOverview())
    vi.useFakeTimers()
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  it('polls a started run until it ends, then reads the overview again', async () => {
    const store = await openStore()
    startMock.mockResolvedValue(makeArkRun({ state: 'queued' }))
    runMock.mockResolvedValueOnce(makeArkRun({ state: 'running' }))
    runMock.mockResolvedValueOnce(makeArkRun({ state: 'succeeded' }))

    await store.start('manual')
    expect(store.running).toBe(true)
    await vi.advanceTimersByTimeAsync(4000)

    expect(store.run?.state).toBe('succeeded')
    expect(overviewMock).toHaveBeenCalledTimes(2)

    await vi.advanceTimersByTimeAsync(10000)
    expect(runMock).toHaveBeenCalledTimes(2)
  })

  it('follows a run that was already working', async () => {
    overviewMock.mockResolvedValue(makeBackupOverview({ running: makeArkRun() }))
    runMock.mockResolvedValue(makeArkRun())
    const store = await openStore()

    await vi.advanceTimersByTimeAsync(2000)

    expect(store.running).toBe(true)
    expect(runMock).toHaveBeenCalledOnce()
    store.close()
  })

  it('stops polling when closed', async () => {
    startMock.mockResolvedValue(makeArkRun())
    const store = await openStore()
    await store.start('verify')

    store.close()
    await vi.advanceTimersByTimeAsync(10000)

    expect(runMock).not.toHaveBeenCalled()
  })

  it('gives a run up after five failed polls in a row', async () => {
    startMock.mockResolvedValue(makeArkRun())
    runMock.mockRejectedValue(new Error('unreachable'))
    const store = await openStore()
    await store.start('manual')

    await vi.advanceTimersByTimeAsync(30000)

    expect(runMock).toHaveBeenCalledTimes(5)
    expect(store.run).toBeNull()
  })

  it('keeps an edited schedule when the overview is read again', async () => {
    const store = await openStore()
    store.draft = { ...store.draft!, keep_days: 30 }

    await store.load()

    expect(store.draft.keep_days).toBe(30)
  })

  it('saves the schedule only when it was edited', async () => {
    const store = await openStore()
    await store.saveDraft()
    expect(configMock).not.toHaveBeenCalled()

    const edited = { ...store.draft!, keep_days: 30 }
    configMock.mockResolvedValue(edited)
    store.draft = edited
    await store.saveDraft()

    expect(configMock).toHaveBeenCalledWith(edited)
    expect(store.draftChanged).toBe(false)
  })
})
