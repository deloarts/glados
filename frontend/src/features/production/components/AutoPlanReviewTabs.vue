<script setup lang="ts">
// The review of an Auto-Plan draft in four tabs, each with its count: what
// needs attention, the orders it places, the orders it re-dates and the
// promises it changes. It opens on what needs attention, or on the placed
// orders when nothing does. The orders left alone are counted above the tabs.
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import { becomesLate, lotsTurningLate } from '../utils/autoPlanLateness'
import AutoPlanAttention from './AutoPlanAttention.vue'
import AutoPlanResultsView from './AutoPlanResultsView.vue'
import AutoPlanRedatedTable from './AutoPlanRedatedTable.vue'
import AutoPlanPromiseChanges from './AutoPlanPromiseChanges.vue'

import type { RedatedOrder } from '../utils/autoPlanRedated'
import type {
  AutoPlanDraftResponse,
  AutoPlanOrderDiffResponse,
  AutoPlanSkippedOrderResponse,
} from '../types/scheduleBoardResponse'

const props = defineProps<{
  draft: AutoPlanDraftResponse
  results: {
    proposals: AutoPlanOrderDiffResponse[]
    skipped: number
    skippedTodaysPlanned: number
    skippedCommitted: number
    skippedOrders: AutoPlanSkippedOrderResponse[]
    redated: RedatedOrder[]
    keptDay: number
  }
  machineNameById: Record<number, string>
  poolNameById: Record<number, string>
}>()

const { t } = useI18n()

const lateLots = computed(() => lotsTurningLate(props.draft.lots))
const lateRows = computed(() => props.results.proposals.filter((row) => becomesLate(row, lateLots.value)))

const counts = computed(() => ({
  attention:
    props.draft.broken_commitments.length + lateRows.value.length + props.results.skippedOrders.length,
  placed: props.results.proposals.length,
  redated: props.results.redated.length,
  promises: props.draft.lots.length + props.draft.projects.length,
}))

type TabKey = keyof typeof counts.value
const tabs: TabKey[] = ['attention', 'placed', 'redated', 'promises']
const activeTab = ref<TabKey>(counts.value.attention > 0 ? 'attention' : 'placed')
</script>

<template>
  <div class="review-tabs">
    <p class="left-alone" data-testid="autoplan-left-alone">
      {{
        t('productionSchedule.autoPlan.review.leftAlone', {
          pinned: results.skipped,
          today: results.skippedTodaysPlanned,
          committed: results.skippedCommitted,
        })
      }}
    </p>
    <Tabs v-model:value="activeTab" class="fill-tabs review-tabs-strip">
      <TabList>
        <Tab v-for="tab in tabs" :key="tab" :value="tab" :data-testid="`autoplan-tab-${tab}`">
          {{ t(`productionSchedule.autoPlan.review.tabs.${tab}`) }}
          <Tag
            class="tab-count"
            :value="String(counts[tab])"
            :severity="tab === 'attention' && counts.attention > 0 ? 'danger' : 'secondary'"
            rounded
          />
        </Tab>
      </TabList>
      <TabPanels>
        <TabPanel value="attention">
          <AutoPlanAttention
            :broken="draft.broken_commitments"
            :shifted="draft.shifted_commitments"
            :late-rows="lateRows"
            :lots="draft.lots"
            :skipped-orders="results.skippedOrders"
          />
        </TabPanel>
        <TabPanel value="placed" class="fill-tabs-panel--contained">
          <AutoPlanResultsView
            :rows="results.proposals"
            :late-lots="lateLots"
            :machine-name-by-id="machineNameById"
            :pool-name-by-id="poolNameById"
          />
        </TabPanel>
        <TabPanel value="redated" class="fill-tabs-panel--contained">
          <AutoPlanRedatedTable
            :rows="results.redated"
            :kept-day="results.keptDay"
            :machine-name-by-id="machineNameById"
            :pool-name-by-id="poolNameById"
          />
        </TabPanel>
        <TabPanel value="promises" class="fill-tabs-panel--contained">
          <AutoPlanPromiseChanges :lots="draft.lots" :projects="draft.projects" />
        </TabPanel>
      </TabPanels>
    </Tabs>
  </div>
</template>

<style scoped lang="scss">
// Fills the height the dialog leaves; fill-tabs keeps the strip's height and
// scrolls only the active panel.
.review-tabs {
  display: flex;
  flex: 1 1 auto;
  flex-direction: column;
  gap: var(--space-2);
  min-height: 0;
}

.left-alone {
  margin: 0;
  font-size: var(--font-size-sm);
  color: var(--p-text-muted-color);
}

.review-tabs-strip {
  flex: 1 1 auto;
}

.tab-count {
  margin-left: var(--space-2);
}
</style>
