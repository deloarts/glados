<script setup lang="ts">
import { ref, shallowRef } from 'vue'

import FilePreviewDialog from '@/core/components/FilePreviewDialog.vue'
import { getMadeItemFileBlob } from '@/features/made-items'
import { getProductionOrderFileBlob } from '../../api/getProductionOrderFileBlob'

// Previews a document of an order's item or an evidence file of the order.
interface PreviewedFile {
  id: number
  file_name: string
  mime_type: string
}

const preview = shallowRef<{ file: PreviewedFile; fetch: () => Promise<Blob> } | null>(null)
const visible = ref(false)

function open(file: PreviewedFile, fetch: () => Promise<Blob>): void {
  preview.value = { file, fetch }
  visible.value = true
}

defineExpose({
  openItemFile: (madeItemId: number, file: PreviewedFile) =>
    open(file, () => getMadeItemFileBlob(madeItemId, file.id)),
  openEvidence: (orderId: number, file: PreviewedFile) =>
    open(file, () => getProductionOrderFileBlob(orderId, file.id)),
})
</script>

<template>
  <FilePreviewDialog
    v-if="preview"
    v-model:visible="visible"
    :filename="preview.file.file_name"
    :mime-type="preview.file.mime_type"
    :fetch-blob="preview.fetch"
  />
</template>
