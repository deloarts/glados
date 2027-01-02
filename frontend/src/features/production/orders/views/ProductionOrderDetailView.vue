<script setup lang="ts">
// /production/orders/:id: the one page of a production order, whatever its
// work is. The part with its model and drawing stands left, the work, the
// results and the evidence right. An inspection order also shows its
// method and offers recording the result.
import { computed, onScopeDispose, ref, useTemplateRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'

import { Permission } from '@/core/auth/permissions'
import { usePageTitle } from '@/core/composables/usePageTitle'
import { useCostAccess } from '@/core/composables/useCostAccess'
import { usePermissions } from '@/core/composables/usePermissions'
import { useHostStore } from '@/core/host/stores/hostStore'
import { LiveResource } from '@/core/realtime/resources'
import { useLiveRefresh } from '@/core/realtime/useLiveRefresh'
import { apiErrorStatus } from '@/core/utils/errors'
import { useInspectionMethodsStore } from '@/features/inspection-methods'
import { useMadeItemLabel } from '@/features/made-items'
import FilesSection from '@/shared/components/files/FilesSection.vue'
import InfoBar from '@/shared/components/resource-view/InfoBar.vue'
import PageLayout from '@/shared/components/resource-view/PageLayout.vue'
import { useLocalizedText } from '@/shared/composables/useLocalizedText'
import { getLot } from '../../api/getLot'
import { getProductionOrderFileBlob } from '../../api/getProductionOrderFileBlob'
import { getProductionOrder } from '../../lots/api/getProductionOrder'
import OrderCostPanel from '../../costs/components/OrderCostPanel.vue'
import { useOrderActionGuards } from '../../queue'
import { useEvidenceDeleteGuard } from '../../composables/useEvidenceDeleteGuard'
import { useProductionOrderFilesStore } from '../../stores/productionOrderFilesStore'
import { useProductionQueueStore } from '../../stores/productionQueueStore'
import { productionOrderPrioritySeverity } from '../../utils/productionOrderStatus'
import OrderActionsHost from '../components/OrderActionsHost.vue'
import OrderItemDialogs from '../components/OrderItemDialogs.vue'
import ProductionOrderTagsCell from '../components/ProductionOrderTagsCell.vue'
import OrderAssessmentPanel from '../components/detail/OrderAssessmentPanel.vue'
import OrderDetailControls from '../components/detail/OrderDetailControls.vue'
import OrderInspectionPanel from '../components/detail/OrderInspectionPanel.vue'
import OrderPartFiles from '../components/detail/OrderPartFiles.vue'
import OrderPartPanel from '../components/detail/OrderPartPanel.vue'
import OrderPausesPanel from '../components/detail/OrderPausesPanel.vue'
import OrderResultsPanel from '../components/detail/OrderResultsPanel.vue'
import OrderWorkPanel from '../components/detail/OrderWorkPanel.vue'
import { EVIDENCE_FILES } from '../utils/evidenceFiles'

import type { LiveSignal } from '@/core/realtime/types'
import type { LotResponse } from '../../types/productionLotsResponse'
import type { ProductionOrderResponse } from '../../types/productionOrdersResponse'

const route = useRoute()
const router = useRouter()
const { t } = useI18n()
const { localize } = useLocalizedText()
const { format: madeItemLabel } = useMadeItemLabel()
const { hasPermission } = usePermissions()
const { canReadCosts } = useCostAccess()
const hostStore = useHostStore()
const evidenceStore = useProductionOrderFilesStore()
const methodsStore = useInspectionMethodsStore()

const orderId = computed(() => Number(route.params.id))

const order = ref<ProductionOrderResponse | null>(null)
const lot = ref<LotResponse | null>(null)
const loading = ref(true)
const notFound = ref(false)
const loadError = ref(false)
const lotError = ref(false)

// ── Load ──────────────────────────────────────────────────────────────

// The newest request wins, so a slow answer never replaces a newer one or
// lands on the page of another order.
let orderRequest = 0
let lotRequest = 0

async function loadLot(): Promise<void> {
  const lotId = order.value?.lot_id
  if (lotId === undefined) return
  const request = ++lotRequest
  try {
    const result = await getLot(lotId)
    if (request !== lotRequest) return
    lot.value = result
    lotError.value = false
  } catch {
    if (request === lotRequest) lotError.value = lot.value === null
  }
}

async function loadOrder(): Promise<void> {
  const request = ++orderRequest
  try {
    const result = await getProductionOrder(orderId.value)
    if (request !== orderRequest) return
    order.value = result
    notFound.value = false
    loadError.value = false
  } catch (e) {
    if (request !== orderRequest) return
    if (apiErrorStatus(e) === 404) {
      order.value = null
      notFound.value = true
    } else if (order.value === null) {
      loadError.value = true
    }
  }
}

async function reload(): Promise<void> {
  const id = orderId.value
  loading.value = true
  await loadOrder()
  await loadLot()
  if (orderId.value === id) loading.value = false
}

watch(
  orderId,
  (id) => {
    // Leaving the route fires this sync watcher before unmount, when the id
    // param is gone and the id is NaN. Nothing should load then.
    if (!Number.isInteger(id)) return
    lotRequest++
    order.value = null
    lot.value = null
    notFound.value = false
    loadError.value = false
    lotError.value = false
    void reload()
  },
  { immediate: true, flush: 'sync' },
)

function concerns(id: () => number | undefined): (signal: LiveSignal) => boolean {
  return (signal) => signal.action === 'bulk' || signal.id === id()
}
useLiveRefresh([LiveResource.PRODUCTION_ORDERS], loadOrder, { filter: concerns(() => orderId.value) })
useLiveRefresh([LiveResource.PRODUCTION_LOTS], loadLot, {
  filter: concerns(() => order.value?.lot_id),
})

// An action's own answer shows at once, ahead of the live signal.
function applyOrder(updated: ProductionOrderResponse): void {
  if (updated.id !== order.value?.id) return
  orderRequest++
  order.value = updated
}
onScopeDispose(
  useProductionQueueStore().onOrdersApplied((orders) => orders.forEach((o) => applyOrder(o))),
)

const pageHeading = computed(() =>
  order.value ? order.value.production_order_number : t('pageTitles.productionOrderDetail'),
)
const { setPageTitle } = usePageTitle()
watch(pageHeading, setPageTitle, { immediate: true })

// ── Derived context ───────────────────────────────────────────────────

const lotsById = computed(() => new Map(lot.value ? [[lot.value.id, lot.value]] : []))
const position = computed(
  () => lot.value?.positions?.find((p) => p.id === order.value?.lot_position_id) ?? null,
)
const isTerminal = computed(
  () => order.value?.status === 'completed' || order.value?.status === 'canceled',
)

const { startBlockedTooltip } = useOrderActionGuards({
  order: () => order.value as ProductionOrderResponse,
  lot: () => lot.value,
  canWrite: () => hasPermission(Permission.WRITE_PRODUCTION_ORDERS),
  canManage: () => hasPermission(Permission.MANAGE_PRODUCTION_ORDERS),
})

// ── Inspection and evidence ───────────────────────────────────────────

const inspectionStep = computed(
  () => position.value?.steps?.find((s) => s.role === 'inspection') ?? null,
)
const canInspect = computed(() => hasPermission(Permission.WRITE_INSPECTIONS))

// The step carries only the method's name, so its description and label
// colors come from the shared method list, which includes archived methods.
watch(
  inspectionStep,
  (step) => {
    if (step && methodsStore.items.length === 0) void methodsStore.refresh()
  },
  { immediate: true },
)
const inspectionMethod = computed(
  () => methodsStore.getById(inspectionStep.value?.inspection_method_id) ?? null,
)

// Reading evidence needs the right to inspect, as the backend enforces. An
// order without an inspection shows the panel only once it holds files.
const canReadEvidence = computed(() => hostStore.storageEnabled && canInspect.value)
watch(
  () => (canReadEvidence.value ? (order.value?.id ?? null) : null),
  (id) => {
    if (id !== null) evidenceStore.fetchFiles(id).catch(() => {})
  },
  { immediate: true },
)
const evidenceFiles = computed(() => (order.value ? evidenceStore.getFiles(order.value.id) : []))
const showEvidence = computed(
  () =>
    canReadEvidence.value && (inspectionStep.value !== null || evidenceFiles.value.length > 0),
)
const { deleteLock, deleteErrorText } = useEvidenceDeleteGuard({
  order: () => order.value,
  requiresEvidence: () => inspectionStep.value?.inspection_method_requires_evidence === true,
  files: () => evidenceFiles.value,
})
const evidenceBlocking = computed(
  () =>
    !isTerminal.value &&
    canReadEvidence.value &&
    inspectionStep.value?.inspection_method_requires_evidence === true &&
    !evidenceFiles.value.some((f) => f.category === 'measurement_report'),
)

const itemDialogs = useTemplateRef<InstanceType<typeof OrderItemDialogs>>('itemDialogs')
</script>

<template>
  <OrderActionsHost v-slot="{ rowActions }" :lots-by-id="lotsById">
    <PageLayout>
      <template #info>
        <InfoBar>
          <template v-if="order">
            <span class="order-number">{{ order.production_order_number }}</span>
            <i
              v-if="order.pinned"
              class="mdi mdi-pin pinned-mark"
              v-tooltip.bottom="t('productionOrders.columns.pinned')"
              :aria-label="t('productionOrders.columns.pinned')"
            />
            <span class="info-sep" />
            <ProductionOrderTagsCell :order="order" />
            <Tag
              :value="t(`productionQueue.priority.${order.priority}`)"
              :severity="productionOrderPrioritySeverity[order.priority]"
            />
            <span class="info-sep" />
            <span class="info-muted">{{
              madeItemLabel(order.made_item_part_number, order.made_item_revision)
            }}</span>
            <template v-if="lot?.made_item_article_name">
              <span class="info-sep" />
              <span class="info-muted">{{ lot.made_item_article_name }}</span>
            </template>
            <template v-if="inspectionStep">
              <span class="info-sep" />
              <Tag
                :value="localize(inspectionStep.inspection_method_name)"
                icon="mdi mdi-clipboard-check-outline"
                :severity="inspectionMethod ? undefined : 'secondary'"
                :style="
                  inspectionMethod
                    ? {
                        color: inspectionMethod.label_font_color,
                        backgroundColor: inspectionMethod.label_color,
                      }
                    : undefined
                "
              />
            </template>
          </template>
          <template v-else-if="loading">
            <Skeleton width="9rem" height="1.5rem" border-radius="1rem" />
            <Skeleton width="5.5rem" height="1.5rem" border-radius="1rem" />
          </template>
        </InfoBar>
      </template>

      <template #controls>
        <OrderDetailControls
          :actions="order ? rowActions(order) : null"
          :is-inspection="inspectionStep !== null"
          @back="router.push('/production/orders')"
          @updated="applyOrder"
        />
      </template>

      <div v-if="notFound" class="state-center state-message">
        <i class="mdi mdi-alert-circle-outline state-icon" aria-hidden="true" />
        <span>{{ t('productionOrderDetail.notFound') }}</span>
      </div>
      <div v-else-if="loadError" class="state-center state-message">
        <i class="mdi mdi-alert-outline state-icon" aria-hidden="true" />
        <span>{{ t('productionOrderDetail.loadError') }}</span>
      </div>

      <!-- Waits for the lot, whose steps decide which panels show. -->
      <div v-else-if="order && (lot || lotError)" class="order-grid">
        <Message v-if="lotError" severity="warn" :closable="false" class="lot-error">
          {{ t('productionOrderDetail.lotError') }}
        </Message>

        <!-- Left: the part and what it is made from and measured against. -->
        <div class="order-column">
          <OrderPartPanel
            :order="order"
            :lot="lot"
            @open-item="itemDialogs?.openMadeItem(order.made_item_id)"
            @open-source="itemDialogs?.openLotSource($event)"
          />
          <OrderPartFiles v-if="hostStore.storageEnabled" :made-item-id="order.made_item_id" />
        </div>

        <!-- Right: the work, its results and its evidence. -->
        <div class="order-column">
          <OrderInspectionPanel
            v-if="inspectionStep"
            :step="inspectionStep"
            :method="inspectionMethod"
            :can-record="canInspect"
            :evidence-blocking="evidenceBlocking"
          />
          <OrderWorkPanel
            :order="order"
            :position="position"
            :start-blocked="startBlockedTooltip"
          />
          <OrderResultsPanel :completions="order.completions ?? []" />
          <OrderCostPanel v-if="canReadCosts" :order="order" />
          <Panel v-if="showEvidence" :header="t('productionOrderDetail.evidence')">
            <FilesSection
              :key="order.id"
              :item-id="order.id"
              :files-store="evidenceStore"
              :multi="EVIDENCE_FILES"
              :can-edit="!isTerminal"
              allow-capture
              :fetch-blob="getProductionOrderFileBlob"
              :delete-lock="deleteLock"
              :delete-error-text="deleteErrorText"
            />
          </Panel>
          <OrderPausesPanel
            v-if="order.interruptions?.length"
            :interruptions="order.interruptions"
          />
          <OrderAssessmentPanel v-if="order.assessment" :assessment="order.assessment" />
        </div>
      </div>
    </PageLayout>
  </OrderActionsHost>

  <OrderItemDialogs ref="itemDialogs" />
</template>

<style scoped lang="scss">
.order-number {
  font-size: var(--font-size-lg);
  font-weight: 600;
}

.pinned-mark {
  color: var(--p-orange-500);
}

.info-muted {
  font-size: var(--font-size-lg);
  color: var(--p-text-muted-color);
}

.state-center {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  flex: 1;
  gap: var(--space-3);
}

.state-message {
  color: var(--p-text-muted-color);
  font-size: var(--font-size-md);

  .state-icon {
    font-size: var(--font-size-3xl);
  }
}

// Fills the page's content card and scrolls inside it. The gap equals the
// card's own padding, so the gutters between panels match the outer ones.
.order-grid {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  align-items: start;
  align-content: start;
  gap: var(--space-2);

  @media (max-width: $bp-lg) {
    grid-template-columns: minmax(0, 1fr);
  }
}

.lot-error {
  grid-column: 1 / -1;
}

.order-column {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  min-width: 0;
}
</style>
