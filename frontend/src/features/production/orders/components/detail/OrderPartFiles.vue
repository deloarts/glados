<script setup lang="ts">
/**
 * The part's 3D model and drawing, what a worker makes the part from and an
 * inspector measures it against, so both get room instead of a file row.
 */
import { computed, defineAsyncComponent, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import FilePreviewDialog from '@/core/components/FilePreviewDialog.vue'
import { useErrorToast } from '@/core/composables/useErrorToast'
import { getMadeItemFileBlob, useMadeItemFilesStore } from '@/features/made-items'
import GladosSpinner from '@/shared/components/GladosSpinner.vue'
import { useBlobObjectUrl } from '@/shared/composables/useBlobObjectUrl'

// Loads the three.js viewer only for items with a mesh.
const MeshViewer = defineAsyncComponent(() => import('@/core/components/MeshViewer.vue'))

const props = defineProps<{ madeItemId: number }>()

const { t } = useI18n()
const { withErrorToast } = useErrorToast()
const filesStore = useMadeItemFilesStore()

watch(
  () => props.madeItemId,
  (id) =>
    void withErrorToast(() => filesStore.fetchFiles(id), {
      summary: t('productionOrderDetail.filesError'),
    }),
  { immediate: true },
)

const files = computed(() => filesStore.getFiles(props.madeItemId))
const meshFile = computed(() => files.value.find((f) => f.category === 'mesh') ?? null)
const drawingFile = computed(() => files.value.find((f) => f.category === 'drawing') ?? null)

const meshBlob = ref<Blob | null>(null)
const meshLoading = ref(false)

watch(
  () => meshFile.value?.id ?? null,
  async (fileId) => {
    meshBlob.value = null
    meshLoading.value = fileId !== null
    if (fileId === null) return
    const blob = await getMadeItemFileBlob(props.madeItemId, fileId).catch(() => null)
    // Another item's model may have been asked for while this one loaded.
    if (meshFile.value?.id !== fileId) return
    meshBlob.value = blob
    meshLoading.value = false
  },
  { immediate: true },
)

// The PDF drawing is previewed through an object URL in the browser viewer.
const { url: drawingUrl, loading: drawingLoading } = useBlobObjectUrl(
  () => drawingFile.value?.id ?? null,
  (fileId) => getMadeItemFileBlob(props.madeItemId, fileId),
)
// A browser without a PDF viewer, such as a headless one, leaves the frame
// blank, so the tile offers the file as a download instead.
const pdfInline = navigator.pdfViewerEnabled !== false

const showDrawing = ref(false)

function fetchDrawing(): Promise<Blob> {
  if (!drawingFile.value) return Promise.reject(new Error('No drawing on file'))
  return getMadeItemFileBlob(props.madeItemId, drawingFile.value.id)
}
</script>

<template>
  <Panel :header="t('productionOrderDetail.model.title')">
    <div v-if="meshLoading" class="viewer-box viewer-state">
      <GladosSpinner :size="28" />
    </div>
    <!-- Wrapped, since MeshViewer fills its parent's height. -->
    <div v-else-if="meshBlob" class="viewer-box">
      <MeshViewer :blob="meshBlob" />
    </div>
    <div v-else class="viewer-box viewer-state viewer-empty">
      <i class="mdi mdi-cube-outline" aria-hidden="true" />
      <span>{{ t('productionOrderDetail.model.empty') }}</span>
    </div>
  </Panel>

  <Panel :header="t('productionOrderDetail.drawing.title')">
    <template #icons>
      <Button
        v-if="drawingFile"
        icon="mdi mdi-arrow-expand"
        size="small"
        text
        rounded
        severity="secondary"
        v-tooltip.top.focus="t('productionOrderDetail.drawing.open')"
        :aria-label="t('productionOrderDetail.drawing.open')"
        @click="showDrawing = true"
      />
    </template>
    <div v-if="drawingLoading" class="viewer-box viewer-state">
      <GladosSpinner :size="28" />
    </div>
    <div
      v-else-if="drawingUrl && pdfInline"
      class="viewer-box drawing-box"
      role="button"
      tabindex="0"
      :aria-label="t('productionOrderDetail.drawing.open')"
      @click="showDrawing = true"
      @keydown.enter="showDrawing = true"
      @keydown.space.prevent="showDrawing = true"
    >
      <iframe
        :src="`${drawingUrl}#toolbar=0&navpanes=0&scrollbar=0&view=FitV`"
        :title="t('productionOrderDetail.drawing.title')"
        class="drawing-frame"
        tabindex="-1"
      />
    </div>
    <div v-else-if="drawingUrl" class="viewer-box viewer-state viewer-empty">
      <i class="mdi mdi-file-pdf-box" aria-hidden="true" />
      <span>{{ t('productionOrderDetail.drawing.notInline') }}</span>
      <Button
        as="a"
        :href="drawingUrl"
        :download="drawingFile?.file_name"
        :label="t('productionOrderDetail.drawing.download')"
        icon="mdi mdi-download"
        size="small"
        severity="secondary"
        outlined
      />
    </div>
    <div v-else class="viewer-box viewer-state viewer-empty">
      <i class="mdi mdi-file-pdf-box" aria-hidden="true" />
      <span>{{ t('productionOrderDetail.drawing.empty') }}</span>
    </div>
  </Panel>

  <FilePreviewDialog
    v-if="drawingFile"
    v-model:visible="showDrawing"
    :filename="drawingFile.file_name"
    :mime-type="drawingFile.mime_type"
    :fetch-blob="fetchDrawing"
  />
</template>

<style scoped lang="scss">
.viewer-box {
  display: flex;
  height: 20rem;
}

.viewer-state {
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: var(--space-2);
}

.viewer-empty {
  height: 8rem;
  color: var(--p-text-muted-color);
  font-size: var(--font-size-sm);

  i {
    font-size: var(--font-size-3xl);
  }
}

.drawing-box {
  overflow: hidden;
  border: 1px solid var(--p-content-border-color);
  border-radius: var(--p-border-radius-sm);
  cursor: pointer;

  &:focus-visible {
    outline: var(--p-focus-ring-width) var(--p-focus-ring-style) var(--p-focus-ring-color);
    outline-offset: -2px;
  }
}

.drawing-frame {
  width: 100%;
  height: 100%;
  border: 0;
  pointer-events: none;
}
</style>
