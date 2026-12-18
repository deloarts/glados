<script setup lang="ts">
// What a planner has to look at before confirming an Auto-Plan draft: the
// commitments it breaks or shifts, the orders that become late only with
// the draft, and the orders the planner could not place.
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { storeToRefs } from 'pinia'

import { useLayoutStore } from '@/core/stores/layoutStore'

import { formatDateOrDash, formatDateTimeOrDash } from '@/core/utils/dates'
import { useMadeItemLabel } from '@/features/made-items'
import { skipReasonLabelKey, skipReasonTooltipKey } from '../utils/autoPlanSkipReasons'
import AutoPlanCommitmentChanges from './AutoPlanCommitmentChanges.vue'

import type {
  AutoPlanOrderDiffResponse,
  AutoPlanSkippedOrderResponse,
  CommitmentChangeResponse,
  PromiseChangeResponse,
} from '../types/scheduleBoardResponse'

const props = defineProps<{
  broken: CommitmentChangeResponse[]
  shifted: CommitmentChangeResponse[]
  lateRows: AutoPlanOrderDiffResponse[]
  lots: PromiseChangeResponse[]
  skippedOrders: AutoPlanSkippedOrderResponse[]
}>()

const { t } = useI18n()
const { format: madeItemLabel } = useMadeItemLabel()
const { isTableGridlinesEnabled, isTableStripedEnabled } = storeToRefs(useLayoutStore())

const targetByLot = computed(() => new Map(props.lots.map((lot) => [lot.number, lot.target_date])))

const empty = computed(
  () =>
    props.broken.length === 0 &&
    props.shifted.length === 0 &&
    props.lateRows.length === 0 &&
    props.skippedOrders.length === 0,
)
</script>

<template>
  <section class="autoplan-attention" data-testid="autoplan-attention">
    <p v-if="empty" class="empty-note">{{ t('productionSchedule.autoPlan.review.attention.none') }}</p>

    <AutoPlanCommitmentChanges :broken="broken" :shifted="shifted" />

    <template v-if="lateRows.length > 0">
      <h3 class="attention-title">
        {{ t('productionSchedule.autoPlan.review.attention.late', { count: lateRows.length }) }}
      </h3>
      <DataTable
        :value="lateRows"
        size="small"
        data-key="order_id"
        :show-gridlines="isTableGridlinesEnabled"
        :striped-rows="isTableStripedEnabled"
        class="sticky-header-table"
        data-testid="autoplan-attention-late"
      >
        <Column header="#" class="column-fit" body-class="row-number">
          <template #body="{ index }">{{ index + 1 }}</template>
        </Column>
        <Column field="production_order_number" class="column-fit" :header="t('productionSchedule.columns.order')" />
        <Column field="lot_number" class="column-fit" :header="t('productionSchedule.columns.lot')" />
        <Column class="column-fit" :header="t('productionSchedule.columns.item')">
          <template #body="{ data }: { data: AutoPlanOrderDiffResponse }">
            {{ madeItemLabel(data.made_item_part_number, data.made_item_revision) }}
          </template>
        </Column>
        <Column class="column-fit" :header="t('productionSchedule.autoPlan.review.attention.ends')">
          <template #body="{ data }: { data: AutoPlanOrderDiffResponse }">
            {{ formatDateTimeOrDash(data.after_planned_end) }}
          </template>
        </Column>
        <Column class="column-fit" :header="t('productionSchedule.autoPlan.review.promises.target')">
          <template #body="{ data }: { data: AutoPlanOrderDiffResponse }">
            {{ formatDateOrDash(targetByLot.get(data.lot_number) ?? null) }}
          </template>
        </Column>
        <Column />
      </DataTable>
    </template>

    <div v-if="skippedOrders.length > 0" class="skipped-orders">
      <h3 class="attention-title">
        {{ t('productionSchedule.autoPlan.skippedOrders.title', { count: skippedOrders.length }) }}
      </h3>
      <DataTable
        :value="skippedOrders"
        size="small"
        data-key="order_id"
        :show-gridlines="isTableGridlinesEnabled"
        :striped-rows="isTableStripedEnabled"
        class="sticky-header-table"
        data-testid="autoplan-attention-skipped"
      >
        <Column header="#" class="column-fit" body-class="row-number">
          <template #body="{ index }">{{ index + 1 }}</template>
        </Column>
        <Column field="production_order_number" class="column-fit" :header="t('productionSchedule.columns.order')" />
        <Column field="lot_number" class="column-fit" :header="t('productionSchedule.columns.lot')" />
        <Column class="column-fit" :header="t('productionSchedule.columns.item')">
          <template #body="{ data }: { data: AutoPlanSkippedOrderResponse }">
            {{ madeItemLabel(data.made_item_part_number, data.made_item_revision) }}
          </template>
        </Column>
        <Column class="column-fit" :header="t('productionSchedule.autoPlan.review.attention.reason')">
          <template #body="{ data }: { data: AutoPlanSkippedOrderResponse }">
            <span v-tooltip.top="t(skipReasonTooltipKey(data.reason))">{{ t(skipReasonLabelKey(data.reason)) }}</span>
          </template>
        </Column>
        <Column />
      </DataTable>
    </div>
  </section>
</template>

<style scoped lang="scss">
.autoplan-attention {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
}

.attention-title {
  margin: 0;
  font-size: var(--font-size-md);
  font-weight: 600;
}

.skipped-orders {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
}

</style>
