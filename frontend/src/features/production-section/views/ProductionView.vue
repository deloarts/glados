<script setup lang="ts">
// The production section page. It is a feature of its own so it can host
// the QA tab next to the production tabs: QA builds on production, so
// production itself must not import it.
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import type { Component } from 'vue'

import { usePhoneLayout } from '@/core/composables/usePhoneLayout'
import { asyncTab } from '@/shared/utils/asyncTab'
import { PRODUCTION_TABS, type ProductionTab } from '../productionTabs'

interface TabConfig {
  value: ProductionTab
  labelKey: string
  icon: string
  component: Component
}

const TABS: TabConfig[] = [
  {
    value: 'lots',
    labelKey: 'production.lots.tabLabel',
    icon: 'mdi-ticket-confirmation-outline',
    component: asyncTab(PRODUCTION_TABS.loaders['lots']),
  },
  {
    value: 'orders',
    labelKey: 'productionOrders.tabLabel',
    icon: 'mdi-clipboard-list-outline',
    component: asyncTab(PRODUCTION_TABS.loaders['orders']),
  },
  {
    value: 'planning',
    labelKey: 'productionPlanning.tabLabel',
    icon: 'mdi-chart-gantt',
    component: asyncTab(PRODUCTION_TABS.loaders['planning']),
  },
  {
    value: 'exceptions',
    labelKey: 'productionExceptions.tabLabel',
    icon: 'mdi-alert-circle-outline',
    component: asyncTab(PRODUCTION_TABS.loaders['exceptions']),
  },
  {
    value: 'capacity',
    labelKey: 'productionSchedule.tabLabel',
    icon: 'mdi-calendar-clock',
    component: asyncTab(PRODUCTION_TABS.loaders['capacity']),
  },
  {
    value: 'qa',
    labelKey: 'productionQa.tabLabel',
    icon: 'mdi-clipboard-check-outline',
    component: asyncTab(PRODUCTION_TABS.loaders['qa']),
  },
  {
    value: 'kpi',
    labelKey: 'productionKpi.tabLabel',
    icon: 'mdi-speedometer',
    component: asyncTab(PRODUCTION_TABS.loaders['kpi']),
  },
]

const LOTS_ROUTE_NAMES = new Set(['ProductionLots', 'ProductionLotsTimeline'])
const ORDERS_ROUTE_NAMES = new Set(['ProductionOrdersBoard'])

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const { tabOffered } = usePhoneLayout()
const shownTabs = computed(() => TABS.filter((tab) => tabOffered(tab.value)))

function resolveTab(): ProductionTab {
  if (typeof route.name === 'string' && LOTS_ROUTE_NAMES.has(route.name)) return 'lots'
  if (typeof route.name === 'string' && ORDERS_ROUTE_NAMES.has(route.name)) return 'orders'
  const param = route.params.tab
  return PRODUCTION_TABS.isTab(param) ? param : PRODUCTION_TABS.defaultTab
}

const activeTab = ref<string>(resolveTab())

watch(activeTab, (tab) => {
  void router.replace(`/production/${tab}`)
})

watch(
  () => [route.name, route.params.tab],
  () => {
    const tab = resolveTab()
    if (tab !== activeTab.value) activeTab.value = tab
  },
)

onMounted(() => {
  PRODUCTION_TABS.preloadWhenIdle(
    shownTabs.value.map((tab) => tab.value).filter((tab) => tab !== activeTab.value),
  )
})
</script>

<template>
  <div class="section-view">
    <Tabs v-model:value="activeTab" class="section-tabs fill-tabs">
      <TabList>
        <Tab v-for="tab in shownTabs" :key="tab.value" :value="tab.value">
          <i :class="`mdi ${tab.icon} tab-icon`" aria-hidden="true" />
          {{ t(tab.labelKey) }}
        </Tab>
      </TabList>
      <TabPanels>
        <TabPanel v-for="tab in shownTabs" :key="tab.value" :value="tab.value">
          <component v-if="activeTab === tab.value" :is="tab.component" />
        </TabPanel>
      </TabPanels>
    </Tabs>
  </div>
</template>

<style scoped lang="scss">
.section-view {
  height: calc(100% + 1rem);
  margin: -0.5rem;
}

.section-tabs {
  height: 100%;
}

.tab-icon {
  margin-right: var(--space-1);
}
</style>
