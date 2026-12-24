import { defineSectionTabs } from '@/shared/utils/sectionTabs'

// The procurement section's tab views. They live outside the section page so the
// router can preload the opened tab together with the page.
export const PROCUREMENT_TABS = defineSectionTabs(
  {
    orders: () => import('@/features/orders/views/OrdersView.vue'),
    quotes: () => import('@/features/quote-requests/views/QuoteRequestsView.vue'),
    'external-work': () => import('@/features/procurement/views/ExternalWorkView.vue'),
    'bought-items-demand': () => import('@/features/procurement/views/BoughtItemDemandsView.vue'),
    'made-items-demand': () =>
      import('@/features/production/made-item-demands/views/MadeItemDemandsView.vue'),
    'source-items-demand': () =>
      import('@/features/production/source-item-demands/views/SourceItemDemandsView.vue'),
  },
  'orders',
)

export type ProcurementTab = keyof typeof PROCUREMENT_TABS.loaders
