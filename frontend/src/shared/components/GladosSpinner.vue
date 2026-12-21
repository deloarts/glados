<script setup lang="ts">
import { useI18n } from 'vue-i18n'

// The app's loading spinner: the G of the Glados wordmark, drawn and undrawn
// in a loop, so the line's end runs round the letter and its start follows.
// It takes the user's primary colour, so it follows their theme.
withDefaults(
  defineProps<{
    /** Width and height in pixels. */
    size?: number
  }>(),
  { size: 32 },
)

const { t } = useI18n()
</script>

<template>
  <span class="glados-spinner" :style="{ '--size': size }" role="status" :aria-label="t('common.loading')">
    <svg viewBox="132 -1434 1434 1434" aria-hidden="true">
      <path pathLength="1" d="M1566 -131Q1566 -103 1556 -79Q1546 -55 1528.5 -37.5Q1511 -20 1487 -10Q1463 0 1435 0H497Q461 0 419.5 -8.5Q378 -17 337.5 -35Q297 -53 260 -81.5Q223 -110 194.5 -150.5Q166 -191 149 -244.5Q132 -298 132 -365V-1069Q132 -1105 140.5 -1146.5Q149 -1188 167 -1228.5Q185 -1269 214 -1306Q243 -1343 283.5 -1371.5Q324 -1400 377 -1417Q430 -1434 497 -1434H1554V-1174H497Q446 -1174 419 -1147Q392 -1120 392 -1067V-365Q392 -315 419.5 -287.5Q447 -260 497 -260H1306V-586H614V-848H1435Q1463 -848 1487 -837.5Q1511 -827 1528.5 -809Q1546 -791 1556 -767.5Q1566 -744 1566 -717Z" />
    </svg>
  </span>
</template>

<style scoped>
.glados-spinner {
  display: inline-block;
  flex: none;
  width: calc(var(--size) * 1px);
  height: calc(var(--size) * 1px);
  vertical-align: middle;
}

.glados-spinner svg {
  display: block;
  width: 100%;
  height: 100%;
  overflow: visible;
}

.glados-spinner path {
  fill: none;
  stroke: var(--p-primary-color);
  /* 1.25px on screen whatever the size, since the G is 1434 units tall */
  stroke-width: calc(1.25px * 1434 / var(--size));
  stroke-linejoin: round;
  stroke-dasharray: 1;
  animation: glados-spin 2.8s cubic-bezier(0.65, 0, 0.35, 1) infinite;
}

@keyframes glados-spin {
  0% {
    stroke-dashoffset: 1;
  }

  50% {
    stroke-dashoffset: 0;
  }

  100% {
    stroke-dashoffset: -1;
  }
}

/* Without motion the whole G shows and breathes. */
@media (prefers-reduced-motion: reduce) {
  .glados-spinner path {
    stroke-dashoffset: 0;
    animation: glados-spin-calm 2.8s ease-in-out infinite alternate;
  }
}

@keyframes glados-spin-calm {
  from {
    opacity: 0.3;
  }

  to {
    opacity: 1;
  }
}
</style>
