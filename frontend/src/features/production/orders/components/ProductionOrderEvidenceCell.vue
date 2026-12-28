<script setup lang="ts">
import { computed, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { getEmptyPlaceholder } from '@/core/utils/emptyValue'
import { useProductionOrderFilesStore } from '../../stores/productionOrderFilesStore'

import type { ProductionOrderFile } from '../../types/productionOrdersResponse'

// The evidence files of an order, one icon each. The store loads the files
// of every row shown in one request.
const props = defineProps<{ orderId: number }>()
const emit = defineEmits<{ preview: [file: ProductionOrderFile] }>()

const { t } = useI18n()
const filesStore = useProductionOrderFilesStore()

watch(
  () => props.orderId,
  (id) => void filesStore.fetchFiles(id),
  { immediate: true },
)

// A measurement report is a PDF or a photo, and the icon says which, so an
// inspector can tell a scan from a photo without opening it.
const files = computed(() =>
  filesStore.getFiles(props.orderId).map((file) => ({
    file,
    isImage: file.mime_type.startsWith('image/'),
  })),
)
</script>

<template>
  <div v-if="files.length > 0" class="evidence-cell">
    <i
      v-for="{ file, isImage } in files"
      :key="file.id"
      class="mdi evidence-icon"
      :class="isImage ? 'mdi-file-image icon-image' : 'mdi-file-pdf-box icon-pdf'"
      role="button"
      tabindex="0"
      v-tooltip.top.focus="t('productionOrders.columns.openFile', { name: file.file_name })"
      :aria-label="t('productionOrders.columns.openFile', { name: file.file_name })"
      data-testid="order-row-evidence"
      @click.stop="emit('preview', file)"
      @keydown.enter.stop="emit('preview', file)"
      @keydown.space.prevent.stop="emit('preview', file)"
    />
  </div>
  <span v-else class="text-muted">{{ getEmptyPlaceholder() }}</span>
</template>

<style scoped lang="scss">
.evidence-cell {
  display: flex;
  align-items: center;
  gap: var(--space-2);
}

.evidence-icon {
  font-size: var(--font-size-2xl);
  cursor: pointer;

  &:hover {
    opacity: 0.75;
  }

  &:focus-visible {
    outline: var(--p-focus-ring-width) var(--p-focus-ring-style) var(--p-focus-ring-color);
    outline-offset: 2px;
  }
}

.icon-pdf {
  color: var(--p-red-500);
}

.icon-image {
  color: var(--p-blue-500);
}
</style>
