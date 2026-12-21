<script setup lang="ts">
import { onBeforeUnmount, onMounted } from 'vue'

// A refused sign-in, written into the emptied password field instead of a
// message under the form. It comes in behind a sheen that sweeps across the
// field, the same sweep the sign-in button plays on hover, stays a moment,
// and leaves behind the sheen sweeping back, which hands the empty field back.
// LoginView remounts it on every refused attempt, so the sweep plays again.
defineProps<{
  message: string
}>()

const emit = defineEmits<{
  /** The text has swept out again and the field is empty. */
  done: []
}>()

/** How long one sweep takes. */
const SWEEP_MS = 450
/** How long the text stays between the two sweeps. */
const HOLD_MS = 2000

const timing = { '--sweep': `${SWEEP_MS}ms`, '--hold': `${HOLD_MS}ms` }

let timer = 0
onMounted(() => {
  timer = window.setTimeout(() => emit('done'), SWEEP_MS * 2 + HOLD_MS)
})
onBeforeUnmount(() => window.clearTimeout(timer))
</script>

<template>
  <span class="field-error" role="alert" :style="timing">
    <span class="field-error-text">{{ message }}</span>
  </span>
</template>

<style scoped lang="scss">
// The sheen and the text run on one linear clock, so the text changes exactly
// where the middle of the sheen passes: the sheen is as wide as the field and
// travels two field widths, so its middle crosses the field in the middle half
// of each sweep. In from the left, out again from the right.
.field-error {
  --leave: calc(var(--sweep) + var(--hold));

  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  // Clear of the eye toggle on the right.
  padding: 0 calc(var(--space-3) + var(--space-6)) 0 var(--space-3);
  overflow: hidden;
  border-radius: 9px;
  pointer-events: none;
  color: var(--auth-error-text);
  font-size: var(--font-size-sm);
  white-space: nowrap;

  &::after {
    content: '';
    position: absolute;
    inset: 0;
    background: linear-gradient(
      105deg,
      transparent 30%,
      var(--auth-error-sheen) 50%,
      transparent 70%
    );
    transform: translateX(-100%);
    animation:
      sheen-in var(--sweep) linear forwards,
      sheen-out var(--sweep) linear var(--leave) forwards;
  }
}

.field-error-text {
  overflow: hidden;
  text-overflow: ellipsis;
  animation:
    text-in var(--sweep) linear both,
    text-out var(--sweep) linear var(--leave) forwards;
}

@keyframes sheen-in {
  from {
    transform: translateX(-100%);
  }

  to {
    transform: translateX(100%);
  }
}

@keyframes sheen-out {
  from {
    transform: translateX(100%);
  }

  to {
    transform: translateX(-100%);
  }
}

@keyframes text-in {
  0%,
  25% {
    clip-path: inset(0 100% 0 0);
  }

  75%,
  100% {
    clip-path: inset(0);
  }
}

@keyframes text-out {
  0%,
  25% {
    clip-path: inset(0);
  }

  75%,
  100% {
    clip-path: inset(0 100% 0 0);
  }
}

@media (prefers-reduced-motion: reduce) {
  .field-error::after {
    display: none;
  }

  .field-error-text {
    animation: none;
  }
}
</style>
