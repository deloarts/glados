<script setup lang="ts">
import { computed, onMounted, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import type { Component } from 'vue'

import { useHostStore } from '@/core/host/stores/hostStore'
import { usePhoneLayout } from '@/core/composables/usePhoneLayout'

import { asyncTab } from '@/shared/utils/asyncTab'
import { useRouteTab } from '@/shared/composables/useRouteTab'
import { RESOURCES_TABS, type ResourcesTab } from '../resourcesTabs'

interface TabConfig {
  value: ResourcesTab
  labelKey: string
  icon: string
  component: Component
}

const TABS: TabConfig[] = [
  {
    value: 'customers',
    labelKey: 'main.sidebar.resources.customers',
    icon: 'mdi-account-tie',
    component: asyncTab(RESOURCES_TABS.loaders['customers']),
  },
  {
    value: 'suppliers',
    labelKey: 'main.sidebar.resources.suppliers',
    icon: 'mdi-store',
    component: asyncTab(RESOURCES_TABS.loaders['suppliers']),
  },
  {
    value: 'contacts',
    labelKey: 'contacts.tabLabel',
    icon: 'mdi-card-account-mail-outline',
    component: asyncTab(RESOURCES_TABS.loaders['contacts']),
  },
  {
    value: 'article-groups',
    labelKey: 'main.sidebar.resources.articleGroups',
    icon: 'mdi-tag',
    component: asyncTab(RESOURCES_TABS.loaders['article-groups']),
  },
  {
    value: 'product-families',
    labelKey: 'main.sidebar.resources.productFamilies',
    icon: 'mdi-shape-outline',
    component: asyncTab(RESOURCES_TABS.loaders['product-families']),
  },
  {
    value: 'fabrication-methods',
    labelKey: 'main.sidebar.resources.fabricationMethods',
    icon: 'mdi-label-variant',
    component: asyncTab(RESOURCES_TABS.loaders['fabrication-methods']),
  },
  {
    value: 'inspection-methods',
    labelKey: 'main.sidebar.resources.inspectionMethods',
    icon: 'mdi-clipboard-check-outline',
    component: asyncTab(RESOURCES_TABS.loaders['inspection-methods']),
  },
  {
    value: 'product-devices',
    labelKey: 'main.sidebar.resources.productDevices',
    icon: 'mdi-engine-outline',
    component: asyncTab(RESOURCES_TABS.loaders['product-devices']),
  },
  {
    value: 'source-item-types',
    labelKey: 'main.sidebar.resources.sourceItemTypes',
    icon: 'mdi-cube-outline',
    component: asyncTab(RESOURCES_TABS.loaders['source-item-types']),
  },
  {
    value: 'machines',
    labelKey: 'main.sidebar.resources.machines',
    icon: 'mdi-robot-industrial',
    component: asyncTab(RESOURCES_TABS.loaders['machines']),
  },
  {
    value: 'machine-pools',
    labelKey: 'main.sidebar.resources.machinePools',
    icon: 'mdi-view-grid-outline',
    component: asyncTab(RESOURCES_TABS.loaders['machine-pools']),
  },
  {
    value: 'crews',
    labelKey: 'crews.tabs.crews',
    icon: 'mdi-account-group-outline',
    component: asyncTab(RESOURCES_TABS.loaders['crews']),
  },
  {
    value: 'holidays',
    labelKey: 'main.sidebar.resources.holidays',
    icon: 'mdi-calendar-remove-outline',
    component: asyncTab(RESOURCES_TABS.loaders['holidays']),
  },
  {
    value: 'printers',
    labelKey: 'main.sidebar.resources.printers',
    icon: 'mdi-printer',
    component: asyncTab(RESOURCES_TABS.loaders['printers']),
  },
  {
    value: 'print-labels',
    labelKey: 'main.sidebar.resources.printLabels',
    icon: 'mdi-tag-text-outline',
    component: asyncTab(RESOURCES_TABS.loaders['print-labels']),
  },
  {
    value: 'print-dockets',
    labelKey: 'main.sidebar.resources.printDockets',
    icon: 'mdi-file-document-outline',
    component: asyncTab(RESOURCES_TABS.loaders['print-dockets']),
  },
  {
    value: 'terminals',
    labelKey: 'terminals.tabLabel',
    icon: 'mdi-monitor-dashboard',
    component: asyncTab(RESOURCES_TABS.loaders['terminals']),
  },
  {
    value: 'infoscreens',
    labelKey: 'infoscreens.tabLabel',
    icon: 'mdi-television-guide',
    component: asyncTab(RESOURCES_TABS.loaders['infoscreens']),
  },
]

const VALID_TABS = new Set(TABS.map((tab) => tab.value))

const { t } = useI18n()
const hostStore = useHostStore()

// The device lists go with the devices feature.
function tabAllowed(tab: string): boolean {
  return tab !== 'product-devices' || hostStore.devicesEnabled
}
const { tabOffered } = usePhoneLayout()
const shownTabs = computed(() =>
  TABS.filter((tab) => tabAllowed(tab.value) && tabOffered(tab.value)),
)

const activeTab = useRouteTab({
  param: 'tab',
  validTabs: VALID_TABS,
  defaultTab: RESOURCES_TABS.defaultTab,
  basePath: '/resources',
  isAllowed: tabAllowed,
})
watch(
  () => tabAllowed(activeTab.value),
  (allowed) => {
    if (!allowed) activeTab.value = RESOURCES_TABS.defaultTab
  },
)

onMounted(() => {
  RESOURCES_TABS.preloadWhenIdle(
    shownTabs.value.map((tab) => tab.value).filter((tab) => tab !== activeTab.value),
  )
})
</script>

<template>
  <div class="section-view">
    <Tabs v-model:value="activeTab" class="section-tabs fill-tabs fill-tabs--contained">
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
