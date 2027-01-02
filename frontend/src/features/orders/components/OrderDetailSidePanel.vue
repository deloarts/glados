<script setup lang="ts">
// The side column of the order page: the note card over the extra costs
// card over the files card, and the order's change log last. The note is
// read-only here and edited through the controls bar; the files card takes
// the remaining height, and each card scrolls on its own.
import { watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { useCostAccess } from '@/core/composables/useCostAccess'
import ChangelogCard from '@/shared/components/changelog/ChangelogCard.vue'
import SectionCard from '@/shared/components/resource-view/SectionCard.vue'
import { useChangelog } from '@/shared/composables/useChangelog'
import { getOrderChangelog } from '../api/getOrderChangelog'
import { useOrderFilesStore } from '../stores/orderFilesStore'
import OrderExtraCostsCard from './OrderExtraCostsCard.vue'
import OrderFilesSection from './OrderFilesSection.vue'
import type { OrderResponse } from '../types/ordersResponse'

const props = defineProps<{
  order: OrderResponse
  canWrite: boolean
  showFiles: boolean
}>()

const { t } = useI18n()
const { canReadCosts } = useCostAccess()

const { entries, loading, error, reload } = useChangelog(() => getOrderChangelog(props.order.id))
const filesStore = useOrderFilesStore()
// The page replaces the order on every change, which may have added lines,
// and a deleted file is noted in the log while the order stays the same.
watch(
  [() => props.order, () => filesStore.getFiles(props.order.id)],
  () => void reload(),
  { immediate: true },
)
</script>

<template>
  <div class="side-panels">
    <SectionCard :title="t('orders.columns.note')" icon="mdi-note-text-outline" class="note-panel">
      <p v-if="order.note" class="note-text">{{ order.note }}</p>
      <p v-else class="note-empty">{{ t('orders.detail.noNoteSet') }}</p>
    </SectionCard>
    <OrderExtraCostsCard v-if="canReadCosts" :order="order" class="extra-costs-panel" />
    <div v-if="showFiles" class="card files-panel">
      <OrderFilesSection :order="order" :can-write="canWrite" multi-layout="stack" />
    </div>
    <ChangelogCard
      class="changelog-panel"
      :entries="entries"
      :loading="loading"
      :error="error"
    />
  </div>
</template>

<style scoped lang="scss">
.side-panels {
  flex: 0 0 auto;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
}

.note-panel {
  flex: 0 0 auto;
  max-height: 12rem;
}

.note-text {
  margin: 0;
  line-height: 1.5;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.note-empty {
  margin: 0;
  color: var(--p-text-muted-color);
  font-style: italic;
}

.extra-costs-panel {
  flex: 0 0 auto;
  max-height: 18rem;
}

.files-panel {
  flex: 1 1 auto;
  min-height: 0;
  overflow-y: auto;
}

.changelog-panel {
  flex: 0 0 auto;
  max-height: 16rem;
  overflow-y: auto;
}
</style>
