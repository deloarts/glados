import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import { Permission } from '@/core/auth/permissions'
import { useAppToast } from '@/core/composables/useAppToast'
import { usePermissions } from '@/core/composables/usePermissions'
import { extractApiError } from '@/core/utils/errors'
import { usePrint } from '@/shared/print'

import type { ProductionOrderResponse } from '../../types/productionOrdersResponse'

export type OrderPrintClassifier = 'production_order_label' | 'production_order_docket'

/**
 * Prints the label or the docket of a production order and toasts the
 * outcome, shared by the queue card and the production orders list.
 * Printing stays available on finished orders, since reprinting a lost
 * label is normal.
 */
export function useProductionOrderPrint() {
  const { t } = useI18n()
  const toast = useAppToast()
  const printService = usePrint()
  const { hasPermission } = usePermissions()

  const canPrint = computed(() => hasPermission(Permission.PRINT_DOCUMENTS))
  const printing = ref<OrderPrintClassifier | null>(null)

  async function print(
    order: ProductionOrderResponse,
    classifier: OrderPrintClassifier,
  ): Promise<void> {
    const i18nStem = classifier === 'production_order_label' ? 'printLabel' : 'printDocket'
    printing.value = classifier
    try {
      const [job] = await printService.print({
        root_type: 'production_order',
        root_id: order.id,
        items: [{ classifier }],
      })
      if (job?.status === 'sent') {
        toast.success(order.production_order_number, t(`productionQueue.card.${i18nStem}Sent`))
      } else {
        toast.error(
          order.production_order_number,
          job?.error_message ?? t(`productionQueue.card.${i18nStem}Failed`),
        )
      }
    } catch (e) {
      toast.error(
        order.production_order_number,
        extractApiError(e) ?? t(`productionQueue.card.${i18nStem}Failed`),
      )
    } finally {
      printing.value = null
    }
  }

  return { canPrint, printing, print }
}
