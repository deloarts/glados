<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import { useDesignatedEditRights } from '@/shared/composables/useDesignatedEditRights'
import ItemImageSection from '@/shared/components/files/ItemImageSection.vue'
import { getProductFileBlob } from '../api/getProductFileBlob'
import { useProductFilesStore } from '../stores/productFilesStore'
import type { ProductResponse } from '../types/productResponse'

const props = defineProps<{
  product: ProductResponse
}>()

const { t } = useI18n()
const filesStore = useProductFilesStore()

// Same rule as the product form dialog: a product's designated user may
// attach files without manage:projects, as the backend allows.
const { canEdit } = useDesignatedEditRights()
const canEditFiles = computed(() => canEdit(props.product))
const missingHint = computed(() =>
  canEditFiles.value ? '' : t('resources.products.detail.editDesignatedOnly'),
)
</script>

<template>
  <div class="files-tab">
    <ItemImageSection
      :item-id="product.id"
      :files-store="filesStore"
      :can-edit="canEditFiles"
      :missing-hint="missingHint"
      i18n-prefix="resources.products.files"
      :fetch-blob="getProductFileBlob"
    />
  </div>
</template>

<style scoped lang="scss">
.files-tab {
  height: 100%;
  overflow-y: auto;
  padding: var(--space-2) 0;
}
</style>
