import { computed, ref } from 'vue'
import { defineStore } from 'pinia'

import { useSequencedFetch } from '@/core/composables/useSequencedFetch'
import {
  acceptSourceShrink,
  getBackupOverview,
  getBackupRun,
  startBackupRun,
  updateBackupConfig,
} from '../api/backupsApi'
import { isRunActive } from '../utils/backups'

import type { ArkRun, ArkRunTrigger, BackupConfig, BackupOverview } from '../types/backupTypes'

const RUN_POLL_MS = 2000
/** Polls in a row that may fail before the run counts as lost. */
const MAX_FAILED_POLLS = 5

/**
 * Backs the backup part of the storage tab. `draft` holds the schedule and
 * retention as the user edits them, so the tab's one save button can store
 * them together with the storage settings. While a run works its progress is
 * polled with a chained `setTimeout`. The section calls `open()` on mount
 * and `close()` on unmount.
 */
export const useBackupStore = defineStore('backup', () => {
  const { loading, error, failed, run: fetchOverview } = useSequencedFetch(getBackupOverview)
  const overview = ref<BackupOverview | null>(null)
  const draft = ref<BackupConfig | null>(null)
  const run = ref<ArkRun | null>(null)

  const running = computed(() => isRunActive(run.value))
  const draftChanged = computed(() => {
    const stored = overview.value?.config
    const edited = draft.value
    if (!stored || !edited) return false
    return (Object.keys(stored) as (keyof BackupConfig)[]).some((key) => stored[key] !== edited[key])
  })

  let opened = false
  let failedPolls = 0
  let timer: ReturnType<typeof setTimeout> | null = null

  function clearTimer(): void {
    if (timer === null) return
    clearTimeout(timer)
    timer = null
  }

  function schedulePoll(): void {
    clearTimer()
    if (!opened || !running.value) return
    timer = setTimeout(() => {
      void poll()
    }, RUN_POLL_MS)
  }

  /** Reads the overview again and keeps a schedule the user is still editing. */
  async function load(): Promise<void> {
    const keepDraft = draftChanged.value
    const result = await fetchOverview()
    if (!result) return
    overview.value = result
    if (!keepDraft) draft.value = result.config ? { ...result.config } : null
    if (result.status?.running && !running.value) run.value = result.status.running
    schedulePoll()
  }

  async function poll(): Promise<void> {
    const id = run.value?.id
    if (!id) return
    try {
      const latest = await getBackupRun(id)
      if (run.value?.id !== id) return
      run.value = latest
      failedPolls = 0
    } catch {
      // Ark may be busy for a moment, so the next poll simply asks again.
      failedPolls += 1
      if (failedPolls >= MAX_FAILED_POLLS) {
        failedPolls = 0
        run.value = null
      }
    }
    if (running.value) schedulePoll()
    else if (opened) await load()
  }

  function open(): void {
    opened = true
    void load()
  }

  function close(): void {
    opened = false
    clearTimer()
    run.value = null
    draft.value = null
  }

  async function start(trigger: ArkRunTrigger): Promise<void> {
    run.value = await startBackupRun(trigger)
    failedPolls = 0
    schedulePoll()
  }

  /** Stores the edited schedule and does nothing when it was not edited. */
  async function saveDraft(): Promise<void> {
    if (!draft.value || !draftChanged.value) return
    const saved = await updateBackupConfig({ ...draft.value })
    if (overview.value) overview.value = { ...overview.value, config: saved }
    draft.value = { ...saved }
  }

  async function confirmShrink(sourceId: string): Promise<void> {
    await acceptSourceShrink(sourceId)
    await load()
  }

  return {
    loading,
    error,
    failed,
    overview,
    draft,
    run,

    running,
    draftChanged,

    load,
    open,
    close,
    start,
    saveDraft,
    confirmShrink,
  }
})
