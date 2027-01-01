import { useI18n } from 'vue-i18n'

import { hasBookedPieces } from '../utils/bookedPieces'
import { productionErrorKey } from '../utils/productionErrors'

import type { ProductionOrderFile, ProductionOrderResponse } from '../types/productionOrdersResponse'

/**
 * Keeps the last measurement report of an inspection with booked results, as
 * the backend enforces: `deleteLock` names the reason on the file's delete
 * button, `deleteErrorText` says it for a delete the backend refused because
 * another terminal was faster.
 */
export function useEvidenceDeleteGuard(options: {
  order: () => ProductionOrderResponse | null
  requiresEvidence: () => boolean
  files: () => ProductionOrderFile[]
}) {
  const { t } = useI18n()

  function deleteLock(): string {
    const order = options.order()
    const isLastReport = options.files().length === 1
    return order && isLastReport && options.requiresEvidence() && hasBookedPieces([order])
      ? t('production.errors.lastMeasurementReport')
      : ''
  }

  function deleteErrorText(e: unknown): string | null {
    const key = productionErrorKey(e)
    return key ? t(key) : null
  }

  return { deleteLock, deleteErrorText }
}
