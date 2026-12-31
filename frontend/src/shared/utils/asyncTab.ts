import { defineAsyncComponent } from 'vue'
import type { Component } from 'vue'

import { isChunkLoadError, reloadOnceFor } from '@/core/utils/chunkReload'
import AsyncChunkFailed from '@/shared/components/layout/AsyncChunkFailed.vue'
import AsyncChunkLoading from '@/shared/components/layout/AsyncChunkLoading.vue'

/**
 * Wraps a dynamic `import()` for use as a hub view's tab panel component.
 *
 * Shows `AsyncChunkLoading` while the chunk is in flight (after a 200ms
 * delay, to avoid a flash for chunks that are already cached) instead of
 * eagerly bundling every tab into the hub's initial chunk. When the chunk is
 * gone because the server was updated, the page reloads itself once. When it
 * still does not arrive, `AsyncChunkFailed` says so and offers a reload.
 */
export function asyncTab(loader: () => Promise<Component>): Component {
  return defineAsyncComponent({
    loader,
    loadingComponent: AsyncChunkLoading,
    errorComponent: AsyncChunkFailed,
    delay: 200,
    onError: (error, _retry, fail) => {
      if (!isChunkLoadError(error)) return fail()
      void reloadOnceFor(window.location.href).then((reloads) => {
        if (!reloads) fail()
      })
    },
  })
}
