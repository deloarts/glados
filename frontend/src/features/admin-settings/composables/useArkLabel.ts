import { useI18n } from 'vue-i18n'

type ArkLabelGroup = 'phases' | 'restoreStates' | 'runStates' | 'triggers'

/**
 * Names the words Ark reports, such as a run's state. A word this version
 * does not know, from a newer Ark, is shown as Ark wrote it.
 */
export function useArkLabel() {
  const { t, te } = useI18n()

  function arkLabel(group: ArkLabelGroup, word: string | null): string {
    if (!word) return ''
    const key = `adminSettings.backup.${group}.${word}`
    return te(key) ? t(key) : word
  }

  return { arkLabel }
}
