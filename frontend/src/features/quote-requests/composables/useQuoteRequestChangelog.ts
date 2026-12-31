import { useChangelog } from '@/shared/composables/useChangelog'
import { getQuoteRequestChangelog } from '../api/getQuoteRequestChangelog'

/** One quote request's change log, see useChangelog. */
export function useQuoteRequestChangelog(id: number) {
  return useChangelog(() => getQuoteRequestChangelog(id))
}
