import { defineSectionTabs } from '@/shared/utils/sectionTabs'

// The workspace section's tab views. They live outside the section page so the
// router can preload the opened tab together with the page.
export const WORKSPACE_TABS = defineSectionTabs(
  {
    products: () => import('@/features/products/views/ProductsManagementView.vue'),
    projects: () => import('@/features/projects/views/ProjectsManagementView.vue'),
  },
  'products',
)

export type WorkspaceTab = keyof typeof WORKSPACE_TABS.loaders
