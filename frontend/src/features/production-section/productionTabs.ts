import { defineSectionTabs } from '@/shared/utils/sectionTabs'

// The production section's tab views. They live outside the section page so the
// router can preload the opened tab together with the page.
export const PRODUCTION_TABS = defineSectionTabs(
  {
    lots: () => import('@/features/production/lots/views/ProductionLotsListView.vue'),
    queue: () => import('@/features/production/queue/views/ProductionQueueView.vue'),
    planning: () => import('@/features/production/planning/views/ProductionPlanningView.vue'),
    wip: () => import('@/features/production/wip/views/ProductionWipView.vue'),
    exceptions: () => import('@/features/production/exceptions/views/ProductionExceptionsView.vue'),
    capacity: () => import('@/features/production/planning/views/ProductionCapacityView.vue'),
    qa: () => import('@/features/production-qa/views/ProductionQaView.vue'),
    kpi: () => import('@/features/production/kpi/views/ProductionKpiView.vue'),
  },
  'queue',
)

export type ProductionTab = keyof typeof PRODUCTION_TABS.loaders
