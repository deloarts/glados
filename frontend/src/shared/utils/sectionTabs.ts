import type { Component } from 'vue'

/** Loads one tab view's chunk. Called twice, it returns the same module. */
export type TabLoader = () => Promise<Component>

export interface SectionTabs<K extends string> {
  /** The tab views, by the route's tab. Each tab is its own chunk. */
  loaders: Record<K, TabLoader>
  /** The tab a route without a valid tab opens. */
  defaultTab: K
  isTab(value: unknown): value is K
  /** Starts loading a route's tab, or the default tab, without waiting for it. */
  preload(tab: unknown): void
  /** Loads the given tabs one after another while the page is idle. */
  preloadWhenIdle(tabs: readonly K[]): void
}

function whenIdle(fn: () => void): void {
  if (typeof window.requestIdleCallback === 'function') {
    window.requestIdleCallback(fn, { timeout: 3000 })
  } else {
    setTimeout(fn, 500)
  }
}

/**
 * Describes a section page's lazy tabs so their code never holds the page up.
 * The router preloads the opened tab in its `beforeEnter`, so the tab loads
 * together with the section page instead of after it, and the section page
 * preloads its other tabs once it is idle, so switching tabs never waits for
 * code. A failed load is left to the tab itself, which loads it again when it
 * mounts and shows the error.
 */
export function defineSectionTabs<K extends string>(
  loaders: Record<K, TabLoader>,
  defaultTab: NoInfer<K>,
): SectionTabs<K> {
  function isTab(value: unknown): value is K {
    return typeof value === 'string' && Object.hasOwn(loaders, value)
  }

  function load(tab: K): Promise<unknown> {
    return loaders[tab]().catch(() => undefined)
  }

  return {
    loaders,
    defaultTab,
    isTab,
    preload(tab) {
      void load(isTab(tab) ? tab : defaultTab)
    },
    // One tab at a time, so a section with many tabs never floods the
    // network or the main thread while the user works on the open one.
    preloadWhenIdle(tabs) {
      const queue = [...tabs]
      const next = () => {
        const tab = queue.shift()
        if (tab !== undefined) void load(tab).then(() => whenIdle(next))
      }
      whenIdle(next)
    },
  }
}
