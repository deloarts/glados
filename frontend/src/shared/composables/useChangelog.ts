import { ref } from 'vue'

import type { ChangelogEntry } from '@/shared/utils/changelog'

/**
 * The change log of one record, read through `load`. A page reloads it
 * whenever the record changes, so a write or a live refresh shows its new
 * lines. The entries already shown stay while a reload runs, and a failed
 * load is shown as an error instead of an empty log. An answer overtaken by
 * a newer reload is dropped.
 */
export function useChangelog(load: () => Promise<ChangelogEntry[]>) {
  const entries = ref<ChangelogEntry[]>([])
  const loading = ref(false)
  const error = ref(false)

  let latest = 0

  async function reload(): Promise<void> {
    const current = ++latest
    loading.value = true
    try {
      const loaded = await load()
      if (current !== latest) return
      entries.value = loaded
      error.value = false
    } catch {
      if (current === latest) error.value = true
    } finally {
      if (current === latest) loading.value = false
    }
  }

  return { entries, loading, error, reload }
}
