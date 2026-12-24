<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue'

// The header's loading bar: a single runner in the header's own foreground
// colour that sweeps across the bottom edge, with no track of its own. When
// loading ends mid sweep, the runner finishes its pass while it fades, so
// the bar never just vanishes.
const props = defineProps<{
  /** Something is loading. */
  active: boolean
}>()

const shown = ref(props.active)
const runner = ref<HTMLElement | null>(null)
let fade: Animation | null = null

function sweep(): Animation | undefined {
  return runner.value?.getAnimations?.()[0]
}

function finish() {
  const animation = sweep()
  const duration = Number(animation?.effect?.getComputedTiming().duration)
  const time = Number(animation?.currentTime)
  if (!animation || !runner.value || !Number.isFinite(duration) || !Number.isFinite(time)) {
    shown.value = false
    return
  }
  // The sweep ends after the pass it is in, and fades over what is left of it.
  const pass = Math.floor(time / duration)
  animation.effect?.updateTiming({ iterations: pass + 1 })
  fade = runner.value.animate([{ opacity: 1 }, { opacity: 0 }], {
    duration: (pass + 1) * duration - time,
    easing: 'ease-in',
    fill: 'forwards',
  })
  void animation.finished.then(
    () => {
      if (!props.active) shown.value = false
    },
    () => undefined,
  )
}

function resume() {
  fade?.cancel()
  fade = null
  sweep()?.effect?.updateTiming({ iterations: Infinity })
}

watch(
  () => props.active,
  (active) => {
    if (active && shown.value) resume()
    else if (active) shown.value = true
    else if (shown.value) finish()
  },
)

onBeforeUnmount(() => fade?.cancel())
</script>

<template>
  <div
    v-if="shown"
    class="global-loading-bar"
    role="progressbar"
    :aria-busy="active"
    :aria-label="$t('common.loading')"
  >
    <div ref="runner" class="global-loading-bar-runner" />
  </div>
</template>

<style scoped lang="scss">
.global-loading-bar {
  position: absolute;
  bottom: 0;
  left: 0;
  right: 0;
  height: 3px;
  overflow: hidden;
  pointer-events: none;
}

// The runner is 40% of the bar wide, so a 250% shift carries it from just
// off the left edge to just off the right one. Its tail fades out, so it
// reads as one soft streak instead of a hard block.
.global-loading-bar-runner {
  width: 40%;
  height: 100%;
  border-radius: 3px;
  background: linear-gradient(
    90deg,
    color-mix(in srgb, var(--header-fg) 0%, transparent),
    var(--header-fg) 70%
  );
  transform: translateX(-100%);
  animation: global-loading-bar-sweep 1.6s cubic-bezier(0.45, 0, 0.25, 1) infinite;
}

@keyframes global-loading-bar-sweep {
  from {
    transform: translateX(-100%);
  }

  to {
    transform: translateX(250%);
  }
}

// Without motion the runner stands still across the whole bar, faintly.
@media (prefers-reduced-motion: reduce) {
  .global-loading-bar-runner {
    width: 100%;
    opacity: 0.6;
    background: var(--header-fg);
    transform: none;
    animation: none;
  }
}
</style>
