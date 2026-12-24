<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'

// Holds a page's table back until the rest of the page is on screen. A
// DataTable takes a long moment to render its rows, and as part of the page's
// first render it would keep the bars above it from showing too. So the page
// first paints its bars with a skeleton table, the real table mounts one frame
// later and fades in once it has rows or its first load has finished. The
// skeleton only stands in for that first load: later refetches, such as a
// filter that matches nothing, keep the table and its filter row on screen.
// A table that loads its rows on its own, without telling its page, leaves
// both props out: its skeleton then stands only until it has mounted.
const props = withDefaults(
  defineProps<{
    /** The table's rows are being fetched. */
    loading?: boolean
    /** The table has no rows. */
    empty?: boolean
    /**
     * The table draws its own card, on a page without the standard content
     * card, so the skeleton draws one too instead of sitting on the page.
     */
    card?: boolean
  }>(),
  { loading: false, empty: false, card: false },
)

/** Skeleton rows, enough to fill a typical screen behind the real ones. */
const SKELETON_ROWS = 12

// The table is mounted, and its first load has settled.
const ready = ref(false)
const settled = ref(false)
// A first load that ends before the table has even asked for it is only an
// empty store, so an empty result counts only once the table had its chance.
let graceOver = false
let frame = 0

/** Runs `fn` after the next frame has been painted. */
function afterPaint(fn: () => void) {
  frame = requestAnimationFrame(() => {
    frame = requestAnimationFrame(fn)
  })
}

function settle() {
  if (!ready.value || settled.value) return
  if (!props.empty || (!props.loading && graceOver)) settled.value = true
}

onMounted(() => {
  afterPaint(() => {
    ready.value = true
    settle()
    afterPaint(() => {
      graceOver = true
      settle()
    })
  })
})
onBeforeUnmount(() => cancelAnimationFrame(frame))

watch(() => [props.loading, props.empty], settle)
</script>

<template>
  <div class="deferred-table" :aria-busy="!settled">
    <div v-if="ready" class="deferred-table-content" :class="{ 'is-shown': settled }">
      <slot />
    </div>
    <div v-if="!settled" class="deferred-table-skeleton" :class="{ card }" aria-hidden="true">
      <div class="skeleton-head"><Skeleton height="1.25rem" /></div>
      <div class="skeleton-head"><Skeleton height="1.75rem" /></div>
      <div v-for="row in SKELETON_ROWS" :key="row" class="skeleton-row">
        <Skeleton width="1.5rem" height="1rem" />
        <Skeleton width="2rem" height="2rem" />
        <Skeleton width="18%" height="1rem" />
        <Skeleton width="34%" height="1rem" />
        <Skeleton width="12%" height="1rem" />
      </div>
    </div>
  </div>
</template>

<style scoped lang="scss">
.deferred-table {
  position: relative;
  flex: 1 1 auto;
  min-width: 0;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

.deferred-table-content {
  flex: 1 1 auto;
  min-height: 0;
  display: flex;
  flex-direction: column;
  opacity: 0;
  transition: opacity 0.18s ease-out;
}

.deferred-table-content.is-shown {
  opacity: 1;
}

.deferred-table-skeleton {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

// The same heights as the small table's header, filter row and rows, so the
// table fades in where its skeleton stood.
.skeleton-head {
  display: flex;
  align-items: center;
  height: 2.6rem;
  flex-shrink: 0;
}

.skeleton-row {
  display: flex;
  align-items: center;
  gap: var(--space-4);
  height: 3.07rem;
  flex-shrink: 0;
  padding: 0 var(--space-3);
}

@media (prefers-reduced-motion: reduce) {
  .deferred-table-content {
    transition: none;
  }
}
</style>
