<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { useI18n } from 'vue-i18n'
import type { Component } from 'vue'

import { usePhoneLayout } from '@/core/composables/usePhoneLayout'

import { asyncTab } from '@/shared/utils/asyncTab'
import { useRouteTab } from '@/shared/composables/useRouteTab'
import { PROCUREMENT_TABS, type ProcurementTab } from '../procurementTabs'

interface TabConfig {
  value: ProcurementTab
  labelKey: string
  icon: string
  component: Component
}

const TABS: TabConfig[] = [
  {
    value: 'orders',
    labelKey: 'procurement.sections.orders',
    icon: 'mdi-cart',
    component: asyncTab(PROCUREMENT_TABS.loaders['orders']),
  },
  {
    value: 'quotes',
    labelKey: 'procurement.sections.quotes',
    icon: 'mdi-scale-balance',
    component: asyncTab(PROCUREMENT_TABS.loaders['quotes']),
  },
  {
    value: 'external-work',
    labelKey: 'procurement.sections.externalWork',
    icon: 'mdi-truck-delivery-outline',
    component: asyncTab(PROCUREMENT_TABS.loaders['external-work']),
  },
  {
    value: 'bought-items-demand',
    labelKey: 'procurement.sections.boughtItemsDemand',
    icon: 'mdi-format-list-checks',
    component: asyncTab(PROCUREMENT_TABS.loaders['bought-items-demand']),
  },
  {
    value: 'made-items-demand',
    labelKey: 'procurement.sections.madeItemsDemand',
    icon: 'mdi-format-list-checks',
    component: asyncTab(PROCUREMENT_TABS.loaders['made-items-demand']),
  },
  {
    value: 'source-items-demand',
    labelKey: 'procurement.sections.sourceItemsDemand',
    icon: 'mdi-format-list-checks',
    component: asyncTab(PROCUREMENT_TABS.loaders['source-items-demand']),
  },
]

const VALID_TABS = new Set(TABS.map((tab) => tab.value))

const { t } = useI18n()
const { tabOffered } = usePhoneLayout()
const shownTabs = computed(() => TABS.filter((tab) => tabOffered(tab.value)))

const activeTab = useRouteTab({
  param: 'section',
  validTabs: VALID_TABS,
  defaultTab: PROCUREMENT_TABS.defaultTab,
  basePath: '/procurement',
})

onMounted(() => {
  PROCUREMENT_TABS.preloadWhenIdle(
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
