<script setup lang="ts">
// The content of a Select option that may be closed to the user. With a
// reason the caller also disables the option itself (`:option-disabled`);
// this wrapper then keeps the reason readable as a tooltip.
defineProps<{ reason: string | null }>()
</script>

<template>
  <!-- OpenVue turns off pointer events inside a disabled option, so a refused
       one turns them back on for its tooltip. It swallows the mousedown that would
       still pick it and the mousemove that would focus it, since Enter picks
       the focused option without asking whether it is disabled. -->
  <!-- eslint-disable-next-line vuejs-accessibility/no-static-element-interactions -- keeps a refused option from being picked, the option element itself is the Select's -->
  <span
    class="refusable-option"
    :class="{ 'refusable-option--refused': reason !== null }"
    :data-testid="reason !== null ? 'refused-option' : undefined"
    v-tooltip.top="reason ?? undefined"
    @mousedown="reason !== null && $event.stopPropagation()"
    @mousemove="reason !== null && $event.stopPropagation()"
  >
    <slot />
  </span>
</template>

<style scoped lang="scss">
.refusable-option {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2);
  width: 100%;
}

.refusable-option--refused {
  pointer-events: auto;
}
</style>
