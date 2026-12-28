<script setup lang="ts">
import { ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { ProductionQueueBoard } from '../../queue'
import { useProductionOrdersMode } from '../composables/useProductionOrdersMode'
import ProductionOrdersListView from './ProductionOrdersListView.vue'

// The production orders tab: the list at /production/orders and the board
// at /production/orders/board. The list is the default, and the tab returns
// to the mode picked last.
const { t } = useI18n()
const { mode, setMode, restoreMode } = useProductionOrdersMode()

// While the tab moves on to the board it shows neither mode, so the list
// does not load a page it will not show.
const redirecting = ref(restoreMode())
watch(mode, () => (redirecting.value = false))
</script>

<template>
  <ProductionQueueBoard v-if="mode === 'board'">
    <template #mode>
      <Button
        :label="t('productionOrders.views.backToList')"
        icon="mdi mdi-format-list-bulleted"
        severity="contrast"
        text
        data-testid="orders-board-list"
        @click="setMode('list')"
      />
    </template>
  </ProductionQueueBoard>
  <ProductionOrdersListView v-else-if="!redirecting" />
</template>
