<script setup lang="ts">
// Running step of the Auto-Plan dialog: the current stage, progress and a
// live table of the orders this user's run placed or skipped, which fills the
// height the dialog leaves.
import { nextTick, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { storeToRefs } from 'pinia'

import { useLayoutStore } from '@/core/stores/layoutStore'
import { useAutoPlanRunStore } from '../stores/autoPlanRunStore'
import { useAutoPlanTargetLabels } from '../composables/useAutoPlanTargetLabels'
import { skipReasonLabelKey, skipReasonTooltipKey } from '../utils/autoPlanSkipReasons'

import type { AutoPlanProgressOrder } from '../types/scheduleBoardResponse'

const props = defineProps<{
  machineNameById: Record<number, string>
  poolNameById: Record<number, string>
}>()

const { t } = useI18n()
const runStore = useAutoPlanRunStore()
const { isTableGridlinesEnabled, isTableStripedEnabled } = storeToRefs(useLayoutStore())
const { placeLabel } = useAutoPlanTargetLabels(
  () => props.machineNameById,
  () => props.poolNameById,
)

// Most orders stay on their machine or in their pool and only get a new
// place in its queue, so the old place shows only when it changed.
function moved(order: AutoPlanProgressOrder): boolean {
  return (
    order.before_machine_id !== order.after_machine_id ||
    order.before_machine_pool_id !== order.after_machine_pool_id
  )
}

function rowClass(order: AutoPlanProgressOrder): string {
  return order.placed ? 'feed-row' : 'feed-row feed-row-skipped'
}

// The table scrolls to the newest row as it streams in.
const feedRef = ref<HTMLElement | null>(null)
watch(
  () => runStore.feed.length,
  async () => {
    await nextTick()
    const scroller = feedRef.value?.querySelector<HTMLElement>('.p-datatable-table-container')
    if (scroller) scroller.scrollTop = scroller.scrollHeight
  },
)
</script>

<template>
  <div class="autoplan-running">
    <p class="stage-label" role="status" aria-live="polite">
      {{ runStore.stage ? t('productionSchedule.autoPlan.progress.' + runStore.stage) : '' }}
    </p>

    <ProgressBar v-if="runStore.percent === null" mode="indeterminate" />
    <ProgressBar v-else :value="runStore.percent" />

    <p v-if="runStore.percent !== null" class="counter-line" role="status" aria-live="polite">
      {{
        t('productionSchedule.autoPlan.progress.counter', {
          current: runStore.current,
          total: runStore.total,
        })
      }}
    </p>

    <p class="background-hint">{{ t('productionSchedule.autoPlan.progress.backgroundHint') }}</p>

    <div ref="feedRef" class="autoplan-feed">
      <DataTable
        :value="runStore.feed"
        data-key="order_id"
        size="small"
        scrollable
        scroll-height="flex"
        class="feed-table"
        :row-class="rowClass"
        :show-gridlines="isTableGridlinesEnabled"
        :striped-rows="isTableStripedEnabled"
      >
        <template #empty>
          <p class="empty-note">{{ t('productionSchedule.autoPlan.progress.feedEmpty') }}</p>
        </template>
        <Column header="#" class="column-fit" body-class="row-number">
          <template #body="{ index }">{{ index + 1 }}</template>
        </Column>
        <Column field="production_order_number" class="column-fit" :header="t('productionSchedule.columns.order')" />
        <Column field="lot_number" class="column-fit" :header="t('productionSchedule.columns.lot')" />
        <Column field="made_item_part_number" class="column-fit" :header="t('productionSchedule.columns.item')" />
        <Column class="column-fit" :header="t('productionSchedule.autoPlan.placed.columns.where')">
          <template #body="{ data }: { data: AutoPlanProgressOrder }">
            <template v-if="moved(data)">
              <span class="text-muted">{{ placeLabel(data.before_machine_id, data.before_machine_pool_id) }}</span>
              →
            </template>
            <span>{{ placeLabel(data.after_machine_id, data.after_machine_pool_id) }}</span>
          </template>
        </Column>
        <Column class="column-fit" :header="t('productionSchedule.autoPlan.progress.columns.outcome')">
          <template #body="{ data }: { data: AutoPlanProgressOrder }">
            <!-- A skip with a reason names it as the result does; the
                 manual-step skip has none and keeps the plain tag. -->
            <Tag
              v-if="!data.placed && data.reason"
              v-tooltip.top="t(skipReasonTooltipKey(data.reason))"
              class="feed-skip-reason"
              :value="t(skipReasonLabelKey(data.reason))"
              severity="secondary"
            />
            <Tag
              v-else-if="!data.placed"
              :value="t('productionSchedule.autoPlan.progress.skippedTag')"
              severity="secondary"
            />
            <Tag v-else :value="t('productionSchedule.autoPlan.progress.placedTag')" severity="success" />
          </template>
        </Column>
        <Column />
      </DataTable>
    </div>
  </div>
</template>

<style scoped lang="scss">
// Fills the dialog, so the table below the progress takes the height left.
.autoplan-running {
  display: flex;
  flex: 1 1 auto;
  flex-direction: column;
  gap: var(--space-2);
  min-height: 0;
}

.stage-label {
  font-weight: 500;
}

.counter-line {
  font-size: var(--font-size-sm);
  color: var(--p-text-muted-color);
}

.background-hint {
  font-size: var(--font-size-xs);
  color: var(--p-text-muted-color);
}

.autoplan-feed {
  display: flex;
  flex: 1 1 auto;
  flex-direction: column;
  min-height: 0;
  margin-top: var(--space-2);
}

.feed-table {
  flex: 1 1 auto;
  min-height: 0;
}

:deep(.feed-row-skipped) {
  color: var(--p-text-muted-color);
}
</style>
