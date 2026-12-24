// The catalogue's tab views, by the route's tab. Each tab is its own chunk.
// The router starts loading the opened tab together with the section page, so
// the tab's bars arrive with the tab strip instead of after it, and the
// section page loads the other tabs once it is idle, so switching tabs never
// waits for code. A loader called twice returns the same module.
export const CATALOGUE_TAB_LOADERS = {
  'bought-items': () => import('@/features/bought-items/views/BoughtItemCatalogueView.vue'),
  'made-items': () => import('@/features/made-items/views/MadeItemCatalogueView.vue'),
  'source-items': () => import('@/features/source-items/views/SourceItemCatalogueView.vue'),
}

export type CatalogueTab = keyof typeof CATALOGUE_TAB_LOADERS

export const DEFAULT_CATALOGUE_TAB: CatalogueTab = 'bought-items'

export function isCatalogueTab(value: unknown): value is CatalogueTab {
  return typeof value === 'string' && Object.hasOwn(CATALOGUE_TAB_LOADERS, value)
}

/**
 * Starts loading a tab's chunk without waiting for it. A failed load is left
 * to the tab itself, which loads it again when it mounts and shows the error.
 */
export function preloadCatalogueTab(tab: unknown): void {
  const key = isCatalogueTab(tab) ? tab : DEFAULT_CATALOGUE_TAB
  CATALOGUE_TAB_LOADERS[key]().catch(() => undefined)
}
