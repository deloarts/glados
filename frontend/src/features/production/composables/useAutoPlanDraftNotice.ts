import { watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { useAppToast } from '@/core/composables/useAppToast'

import { useAutoPlanRunStore } from '../stores/autoPlanRunStore'

/**
 * Says that this tab's Auto-Plan run has a draft ready when it ends while no
 * Auto-Plan dialog is mounted, for example after the planner left the page.
 * A mounted dialog opens the review itself instead, and the next dialog
 * opened shows the draft. Call it once from an app-lifetime scope.
 */
export function useAutoPlanDraftNotice(): void {
  const { t } = useI18n()
  const toast = useAppToast()
  const runStore = useAutoPlanRunStore()

  watch(
    () => runStore.result,
    (result) => {
      if (result && runStore.dialogHosts === 0) {
        toast.info(t('productionSchedule.autoPlan.review.ready'), undefined, { sticky: true })
      }
    },
  )
}
