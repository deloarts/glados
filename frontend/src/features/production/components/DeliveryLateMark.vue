<script setup lang="ts">
// The clock mark of an order whose lot will miss its target date, with the
// date and the days in its tooltip. It draws nothing for an order in time.
// `quiet` drops the red, for the floor's cards: there it is information and no
// call to hurry, and with a full shop most cards carry it.
import { useDeliveryLateTooltip, type DeliveryLateness } from '../composables/useDeliveryLateTooltip'

const props = defineProps<{
  order: DeliveryLateness
  quiet?: boolean
}>()

const tooltip = useDeliveryLateTooltip(() => props.order)
</script>

<template>
  <i
    v-if="tooltip"
    v-tooltip.top="tooltip"
    class="mdi mdi-clock-alert-outline delivery-late-mark"
    :class="{ 'delivery-late-mark--quiet': quiet }"
    role="img"
    :aria-label="tooltip"
  />
</template>

<style scoped lang="scss">
.delivery-late-mark {
  color: var(--p-red-500);
}

.delivery-late-mark--quiet {
  color: var(--p-text-muted-color);
}
</style>
