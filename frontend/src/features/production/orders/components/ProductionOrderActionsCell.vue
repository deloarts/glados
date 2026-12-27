<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import { hasAction } from '@/core/utils/lifecycleActions'
import { useOrderActionGuards, useOrderCardMoreMenu } from '../../queue'
import ExpectedSetupDialog from '../../components/ExpectedSetupDialog.vue'

import type { ProductionOrderResponse } from '../../types/productionOrdersResponse'
import type { LotResponse } from '../../types/productionLotsResponse'

// The actions of one row of the production orders list: the queue card's
// actions as icon buttons, with the same guards and the same More menu.
const props = defineProps<{
  order: ProductionOrderResponse
  lot: LotResponse | null
  canWrite: boolean
  canManage: boolean
}>()

const emit = defineEmits<{
  start: [order: ProductionOrderResponse]
  pause: [order: ProductionOrderResponse]
  cancel: [order: ProductionOrderResponse]
  split: [order: ProductionOrderResponse]
  merge: [order: ProductionOrderResponse]
  complete: [order: ProductionOrderResponse]
  scrap: [order: ProductionOrderResponse]
  'toggle-pin': [order: ProductionOrderResponse]
  uncommit: [order: ProductionOrderResponse]
}>()

const { t } = useI18n()

const { canOperateInspection, startBlocked, writeBlocked, manageBlocked, completeBlocked, startBlockedTooltip } =
  useOrderActionGuards({
    order: () => props.order,
    lot: () => props.lot,
    canWrite: () => props.canWrite,
    canManage: () => props.canManage,
  })

const isTerminal = computed(
  () => props.order.status === 'completed' || props.order.status === 'canceled',
)

const startLabel = computed(() =>
  props.order.status === 'paused'
    ? t('productionQueue.card.actions.resume')
    : t('productionQueue.card.actions.start'),
)

const showExpectedSetup = ref(false)
const moreMenu = ref()
const moreMenuItems = useOrderCardMoreMenu({
  order: () => props.order,
  writeBlocked,
  manageBlocked,
  run: {
    split: () => emit('split', props.order),
    merge: () => emit('merge', props.order),
    uncommit: () => emit('uncommit', props.order),
    scrap: () => emit('scrap', props.order),
    cancel: () => emit('cancel', props.order),
  },
  openExpectedSetup: () => (showExpectedSetup.value = true),
})

const pinLabel = computed(() =>
  props.order.pinned ? t('productionQueue.card.unpin') : t('productionQueue.card.pin'),
)
</script>

<template>
  <!-- The cell's clicks act on the row's order and never open the row. -->
  <!-- eslint-disable-next-line vuejs-accessibility/click-events-have-key-events, vuejs-accessibility/no-static-element-interactions -- only stops the row click below the buttons -->
  <div v-if="!isTerminal" class="row-actions" @click.stop>
    <span
      v-if="order.status === 'queued' || order.status === 'paused'"
      v-tooltip.top="startBlockedTooltip ?? startLabel"
    >
      <Button
        icon="mdi mdi-play"
        text
        rounded
        size="small"
        severity="success"
        :aria-label="startLabel"
        :disabled="!canWrite || startBlocked"
        data-testid="order-row-start"
        @click="emit('start', order)"
      />
    </span>
    <span
      v-if="hasAction(order, 'pause')"
      v-tooltip.top="writeBlocked || t('productionQueue.card.actions.pause')"
    >
      <Button
        icon="mdi mdi-pause"
        text
        rounded
        size="small"
        severity="warn"
        :aria-label="t('productionQueue.card.actions.pause')"
        :disabled="!canWrite"
        data-testid="order-row-pause"
        @click="emit('pause', order)"
      />
    </span>
    <span
      v-if="hasAction(order, 'record_completion')"
      v-tooltip.top="completeBlocked ?? t('productionQueue.card.actions.complete')"
    >
      <Button
        icon="mdi mdi-check"
        text
        rounded
        size="small"
        severity="success"
        :aria-label="t('productionQueue.card.actions.complete')"
        :disabled="!canWrite || !canOperateInspection"
        data-testid="order-row-complete"
        @click="emit('complete', order)"
      />
    </span>
    <span v-tooltip.top="manageBlocked || pinLabel">
      <Button
        :icon="order.pinned ? 'mdi mdi-pin' : 'mdi mdi-pin-outline'"
        text
        rounded
        size="small"
        :severity="order.pinned ? 'warn' : 'secondary'"
        :aria-label="pinLabel"
        :disabled="!canManage"
        data-testid="order-row-pin"
        @click="emit('toggle-pin', order)"
      />
    </span>
    <span v-tooltip.top="writeBlocked || t('productionQueue.card.actions.more')">
      <Button
        icon="mdi mdi-dots-horizontal"
        text
        rounded
        size="small"
        severity="secondary"
        :aria-label="t('productionQueue.card.actions.more')"
        :disabled="!canWrite"
        data-testid="order-row-more"
        @click="moreMenu?.toggle($event)"
      />
    </span>
    <Menu ref="moreMenu" :model="moreMenuItems" popup />
    <ExpectedSetupDialog
      v-if="showExpectedSetup"
      v-model:visible="showExpectedSetup"
      :order="order"
    />
  </div>
</template>
