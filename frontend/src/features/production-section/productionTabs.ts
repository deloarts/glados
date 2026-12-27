import { defineSectionTabs } from '@/shared/utils/sectionTabs'

// The production section's tab views. They live outside the section page so the
// router can preload the opened tab together with the page.
export const PRODUCTION_TABS = defineSectionTabs(
  {
    lots: () => import('@/features/production/lots/views/ProductionLotsListView.vue'),
    orders: () => import('@/features/production/orders/views/ProductionOrdersView.vue'),
    planning: () => import('@/features/production/planning/views/ProductionPlanningView.vue'),
    exceptions: () => import('@/features/production/exceptions/views/ProductionExceptionsView.vue'),
    capacity: () => import('@/features/production/planning/views/ProductionCapacityView.vue'),
    qa: () => import('@/features/production-qa/views/ProductionQaView.vue'),
    kpi: () => import('@/features/production/kpi/views/ProductionKpiView.vue'),
  },
  'orders',
)

export type ProductionTab = keyof typeof PRODUCTION_TABS.loaders
