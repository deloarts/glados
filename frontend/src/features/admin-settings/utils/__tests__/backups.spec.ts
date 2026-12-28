import { describe, expect, it } from 'vitest'

import { makeArkRun } from '@/test-utils/backupFactories'
import { isRunActive, restoreVariables, runProgress, shrunkSources } from '../backups'

const PROGRESS = {
  source: 'local',
  files_done: 1,
  files_total: 4,
  bytes_done: 9,
  bytes_total: 10,
  estimate: false,
}

describe('isRunActive', () => {
  it('is true while a run waits or works', () => {
    expect(isRunActive(makeArkRun({ state: 'queued' }))).toBe(true)
    expect(isRunActive(makeArkRun({ state: 'running' }))).toBe(true)
    expect(isRunActive(makeArkRun({ state: 'succeeded' }))).toBe(false)
    expect(isRunActive(null)).toBe(false)
  })
})

describe('runProgress', () => {
  it('counts files first and bytes when the files are unknown', () => {
    expect(runProgress(makeArkRun({ progress: PROGRESS }))).toBe(25)
    expect(runProgress(makeArkRun({ progress: { ...PROGRESS, files_total: null } }))).toBe(90)
  })

  it('is unknown before Ark counted the work and full once the run ended', () => {
    expect(runProgress(makeArkRun())).toBeNull()
    expect(runProgress(makeArkRun({ state: 'failed' }))).toBe(100)
  })
})

describe('shrunkSources', () => {
  it('names each shrunk source once', () => {
    const issues = [
      { code: 'source_shrunk', message: 'x', source: 'local' },
      { code: 'source_shrunk', message: 'y', source: 'local' },
      { code: 'source_unreachable', message: 'z', source: 's3' },
    ]
    expect(shrunkSources(makeArkRun({ issues }))).toEqual(['local'])
    expect(shrunkSources(null)).toEqual([])
  })
})

describe('restoreVariables', () => {
  it('names the backup twice and the request time in UTC to the minute', () => {
    const now = new Date(Date.UTC(2026, 11, 12, 9, 30, 41))
    expect(restoreVariables('b1', now)).toEqual([
      { name: 'ARK_RESTORE_BACKUP', value: 'b1' },
      { name: 'ARK_RESTORE_CONFIRM', value: 'b1' },
      { name: 'ARK_RESTORE_REQUEST', value: '2026-12-12T09:30Z' },
      { name: 'COMPOSE_PROFILES', value: 'ark-restore' },
    ])
  })
})
