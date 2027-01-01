<script setup lang="ts">
/**
 * The controls bar of one production order: back to the list, the order's
 * lifecycle with the queue card's guards, its prints, the documents of an
 * inspection and the More menu. The parent hosts the dialogs and hands in
 * the order's actions.
 */
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import { Permission } from '@/core/auth/permissions'
import { useErrorToast } from '@/core/composables/useErrorToast'
import { usePermissions } from '@/core/composables/usePermissions'
import { useHostStore } from '@/core/host/stores/hostStore'
import { hasAction } from '@/core/utils/lifecycleActions'
import ControlsBar from '@/shared/components/resource-view/ControlsBar.vue'
import ShareButton from '@/shared/components/resource-view/ShareButton.vue'
import { useMissingPermission } from '@/shared/composables/useMissingPermission'
import { HelpButton } from '@/shared/help'
import { ReportExportDialog, useReportExport } from '@/shared/reports'
import { disabledItemTooltipPt } from '@/shared/utils/menuItemTooltip'
import ExpectedSetupDialog from '../../../components/ExpectedSetupDialog.vue'
import {
  useOrderActionGuards,
  useOrderCardMoreMenu,
  useProductionOrderPrint,
} from '../../../queue'
import { inspectionReportSpec } from '../../../lots/utils/inspectionReport'
import { useProductionOrderFilesStore } from '../../../stores/productionOrderFilesStore'
import { useProductionQueueStore } from '../../../stores/productionQueueStore'
import { EVIDENCE_ACCEPT } from '../../utils/evidenceFiles'

import type { ProductionOrderResponse } from '../../../types/productionOrdersResponse'
import type { ProductionOrderRowActions } from '../../composables/useProductionOrderRowMenu'

const props = defineProps<{
  /** What the order can do, null until it has loaded. */
  actions: ProductionOrderRowActions | null
  isInspection: boolean
}>()

const emit = defineEmits<{
  back: []
  /** The expected setup saved a new version of the order. */
  updated: [order: ProductionOrderResponse]
}>()

const { t } = useI18n()
const { hasPermission } = usePermissions()
const { missing } = useMissingPermission()
const { withErrorToast } = useErrorToast()
const hostStore = useHostStore()
const evidenceStore = useProductionOrderFilesStore()
const queueStore = useProductionQueueStore()

// Read only behind the template's check for a loaded order, since the
// computeds below are lazy.
const current = (): ProductionOrderRowActions => props.actions as ProductionOrderRowActions

const order = computed(() => props.actions?.order ?? null)
const busy = computed(() => order.value !== null && queueStore.busyOrderIds.has(order.value.id))
const isTerminal = computed(
  () => order.value?.status === 'completed' || order.value?.status === 'canceled',
)
const isStartable = computed(
  () => order.value?.status === 'queued' || order.value?.status === 'paused',
)

const { startBlocked, startBlockedTooltip, writeBlocked, manageBlocked, completeBlocked, scrapBlocked } =
  useOrderActionGuards({
    order: () => current().order,
    lot: () => current().lot,
    canWrite: () => current().canWrite,
    canManage: () => current().canManage,
  })

// ── Recording ─────────────────────────────────────────────────────────

const canInspect = computed(() => hasPermission(Permission.WRITE_INSPECTIONS))
const inspectBlocked = computed(() =>
  canInspect.value ? undefined : t('productionOrderDetail.recordPermissionTooltip'),
)
const recordBlocked = computed(
  () => (props.isInspection ? inspectBlocked.value : undefined) ?? completeBlocked.value,
)

// ── Prints and More ───────────────────────────────────────────────────

const { canPrint, printing, print } = useProductionOrderPrint()
const printBlocked = computed(() =>
  canPrint.value ? undefined : missing(Permission.PRINT_DOCUMENTS),
)

const showExpectedSetup = ref(false)
const moreMenu = ref<{ toggle(event: Event): void }>()
const moreItems = useOrderCardMoreMenu({
  order: () => current().order,
  writeBlocked,
  manageBlocked,
  scrapBlocked,
  run: {
    split: () => current().onSplit?.(current().order),
    merge: () => current().onMerge?.(current().order),
    uncommit: () => current().onUncommit?.(current().order),
    scrap: () => current().onScrap?.(current().order),
    cancel: () => current().onCancel?.(current().order),
  },
  openExpectedSetup: () => (showExpectedSetup.value = true),
})

// ── Documents ─────────────────────────────────────────────────────────

const documentInput = ref<HTMLInputElement | null>(null)
const uploading = ref(false)

// Photos and reports land in the evidence category the evidence panel lists.
async function onDocumentsPicked(e: Event): Promise<void> {
  const input = e.target as HTMLInputElement
  const picked = Array.from(input.files ?? [])
  // Cleared so picking the same file again still fires a change.
  input.value = ''
  const id = order.value?.id
  if (id === undefined || picked.length === 0) return
  uploading.value = true
  try {
    for (const file of picked) {
      await withErrorToast(() => evidenceStore.upload(id, file, 'measurement_report'), {
        summary: t('productionOrderDetail.addDocumentError', { name: file.name }),
      })
    }
  } finally {
    uploading.value = false
  }
}

const { visible: reportVisible, report, open: openReport } = useReportExport()

function openInspectionReport(): void {
  const lot = props.actions?.lot
  if (lot) {
    openReport(
      inspectionReportSpec(lot, t('production.lots.report.title', { lot: lot.lot_number })),
    )
  }
}
</script>

<template>
  <ControlsBar>
    <template #start>
      <Button
        icon="mdi mdi-arrow-left"
        :label="t('productionOrderDetail.back')"
        severity="contrast"
        text
        @click="emit('back')"
      />

      <template v-if="actions && order">
        <!-- Each span carries the tooltip, since a disabled button shows
             none of its own. -->
        <template v-if="!isTerminal">
          <Divider layout="vertical" />
          <span v-if="isStartable" v-tooltip.bottom="startBlockedTooltip">
            <Button
              :label="
                order.status === 'paused'
                  ? t('productionQueue.card.actions.resume')
                  : t('productionQueue.card.actions.start')
              "
              icon="mdi mdi-play-circle-outline"
              severity="contrast"
              text
              :loading="busy"
              :disabled="!actions.canWrite || startBlocked"
              data-testid="order-start"
              @click="actions.onStart?.(order)"
            />
          </span>
          <span v-if="hasAction(order, 'pause')" v-tooltip.bottom="writeBlocked || undefined">
            <Button
              :label="t('productionQueue.card.actions.pause')"
              icon="mdi mdi-pause"
              severity="contrast"
              text
              :disabled="busy || !actions.canWrite"
              data-testid="order-pause"
              @click="actions.onPause?.(order)"
            />
          </span>
          <span v-if="hasAction(order, 'record_completion')" v-tooltip.bottom="recordBlocked">
            <Button
              :label="
                isInspection
                  ? t('productionOrderDetail.record')
                  : t('productionQueue.card.actions.complete')
              "
              :icon="isInspection ? 'mdi mdi-clipboard-check-outline' : 'mdi mdi-check'"
              severity="contrast"
              text
              :disabled="busy || recordBlocked !== undefined"
              data-testid="order-record"
              @click="actions.onComplete?.(order)"
            />
          </span>
          <span v-tooltip.bottom="manageBlocked || undefined">
            <Button
              :label="
                order.pinned ? t('productionQueue.card.unpin') : t('productionQueue.card.pin')
              "
              :icon="order.pinned ? 'mdi mdi-pin-off-outline' : 'mdi mdi-pin-outline'"
              severity="contrast"
              text
              :disabled="busy || !actions.canManage"
              data-testid="order-pin"
              @click="actions.onTogglePin?.(order)"
            />
          </span>
          <span v-if="moreItems.length > 0" v-tooltip.bottom="writeBlocked || undefined">
            <Button
              :label="t('productionOrderDetail.more')"
              icon="mdi mdi-dots-horizontal"
              severity="contrast"
              text
              aria-haspopup="true"
              :disabled="busy || !actions.canWrite"
              data-testid="order-more"
              @click="moreMenu?.toggle($event)"
            />
          </span>
        </template>

        <template v-if="isInspection">
          <Divider layout="vertical" />
          <span
            v-if="hostStore.storageEnabled && !isTerminal"
            v-tooltip.bottom="inspectBlocked"
          >
            <Button
              :label="t('productionOrderDetail.addDocument')"
              icon="mdi mdi-camera-plus-outline"
              severity="contrast"
              text
              :loading="uploading"
              :disabled="!canInspect"
              data-testid="order-add-document"
              @click="documentInput?.click()"
            />
          </span>
          <Button
            :label="t('production.lots.report.print')"
            icon="mdi mdi-file-certificate-outline"
            severity="contrast"
            text
            :disabled="!actions.lot"
            data-testid="order-inspection-report"
            @click="openInspectionReport"
          />
        </template>

        <Divider layout="vertical" />
        <span v-tooltip.bottom="printBlocked">
          <Button
            :label="t('productionQueue.card.printLabel')"
            icon="mdi mdi-tag-outline"
            severity="contrast"
            text
            :loading="printing === 'production_order_label'"
            :disabled="!canPrint"
            data-testid="order-print-label"
            @click="print(order, 'production_order_label')"
          />
        </span>
        <span v-tooltip.bottom="printBlocked">
          <Button
            :label="t('productionQueue.card.printDocket')"
            icon="mdi mdi-file-document-outline"
            severity="contrast"
            text
            :loading="printing === 'production_order_docket'"
            :disabled="!canPrint"
            data-testid="order-print-docket"
            @click="print(order, 'production_order_docket')"
          />
        </span>
      </template>
    </template>
    <template #handbook>
      <ShareButton :public-id="order?.public_id" />
      <HelpButton rounded />
    </template>
  </ControlsBar>

  <!-- Outside the bar, whose phone menu closes and hides what it holds. -->
  <Menu v-if="actions" ref="moreMenu" :model="moreItems" popup :pt="disabledItemTooltipPt" />

  <input
    ref="documentInput"
    type="file"
    aria-hidden="true"
    tabindex="-1"
    class="hidden-input"
    :accept="EVIDENCE_ACCEPT"
    multiple
    data-testid="order-document-input"
    @change="onDocumentsPicked"
  />

  <ExpectedSetupDialog
    v-if="order && showExpectedSetup"
    v-model:visible="showExpectedSetup"
    :order="order"
    @saved="emit('updated', $event)"
  />

  <ReportExportDialog v-model:visible="reportVisible" :report="report">
    <template #handbook>
      <HelpButton slug="production/inspection-report" icon="mdi mdi-help" rounded />
    </template>
  </ReportExportDialog>
</template>

<style scoped lang="scss">
.hidden-input {
  display: none;
}
</style>
