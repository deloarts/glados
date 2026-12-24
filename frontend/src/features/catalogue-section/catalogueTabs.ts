import { defineSectionTabs } from '@/shared/utils/sectionTabs'

// The catalogue's tab views. They live outside the section page so the router
// can preload the opened tab together with the page.
export const CATALOGUE_TABS = defineSectionTabs(
  {
    'bought-items': () => import('@/features/bought-items/views/BoughtItemCatalogueView.vue'),
    'made-items': () => import('@/features/made-items/views/MadeItemCatalogueView.vue'),
    'source-items': () => import('@/features/source-items/views/SourceItemCatalogueView.vue'),
  },
  'bought-items',
)

export type CatalogueTab = keyof typeof CATALOGUE_TABS.loaders
