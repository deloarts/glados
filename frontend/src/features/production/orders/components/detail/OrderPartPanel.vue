<script setup lang="ts">
/**
 * What the order produces and what it belongs to: the part with its picture,
 * lot, project, quantity and source material, each opening its own dialog or
 * page. The parent hosts the item dialogs.
 */
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import FilePreviewDialog from '@/core/components/FilePreviewDialog.vue'
import { useHostStore } from '@/core/host/stores/hostStore'
import { formatDateOrDash } from '@/core/utils/dates'
import { getEmptyPlaceholder } from '@/core/utils/emptyValue'
import { MadeItemThumbnailCell, useMadeItemLabel, useMadeItemPicturesStore } from '@/features/made-items'
import { useShownPicture } from '@/shared/pictures'
import ProductionOrderPiecesCell from '../ProductionOrderPiecesCell.vue'
import ProductionOrderSourceCell from '../ProductionOrderSourceCell.vue'

import type { ProductionOrderResponse } from '../../../types/productionOrdersResponse'
import type { LotResponse } from '../../../types/productionLotsResponse'

const props = defineProps<{
  order: ProductionOrderResponse
  /** null while the lot loads, or when it could not be loaded. */
  lot: LotResponse | null
}>()

const emit = defineEmits<{
  'open-item': []
  'open-source': [lot: LotResponse]
}>()

const { t } = useI18n()
const hostStore = useHostStore()
const { format: madeItemLabel } = useMadeItemLabel()

const itemLabel = computed(() =>
  madeItemLabel(props.order.made_item_part_number, props.order.made_item_revision),
)

const shownPicture = useShownPicture(useMadeItemPicturesStore(), () => props.order.made_item_id)
const preview = ref<{ name: string; fetch: () => Promise<Blob> } | null>(null)
const showPreview = ref(false)

function openPicture(): void {
  const picture = shownPicture.value
  if (!picture) return
  preview.value = { name: picture.name, fetch: picture.fetchImage }
  showPreview.value = true
}
</script>

<template>
  <Panel :header="t('productionOrderDetail.part.title')">
    <div class="part-layout">
      <button
        v-if="hostStore.storageEnabled"
        type="button"
        class="part-thumb"
        @click="openPicture"
      >
        <MadeItemThumbnailCell
          :item-id="order.made_item_id"
          :item-name="lot?.made_item_article_name || order.made_item_part_number"
          size="6rem"
          no-image-icon="mdi mdi-image-off-outline"
        />
      </button>
      <div class="detail-grid">
        <div class="field">
          <span class="field-label">{{ t('productionOrderDetail.part.item') }}</span>
          <button type="button" class="field-value link-button" @click="emit('open-item')">
            {{ itemLabel }}
          </button>
          <span v-if="lot?.made_item_article_name" class="field-sub">{{
            lot.made_item_article_name
          }}</span>
        </div>
        <div class="field">
          <span class="field-label">{{ t('productionOrderDetail.part.lot') }}</span>
          <RouterLink :to="`/production/lots/${order.lot_id}`" class="field-value field-link">
            {{ order.lot_number }}
          </RouterLink>
        </div>
        <div class="field">
          <span class="field-label">{{ t('productionOrderDetail.part.position') }}</span>
          <span class="field-value"
            >{{ order.lot_position_sequence }} / {{ order.lot_position_count }}</span
          >
        </div>
        <div class="field">
          <span class="field-label">{{ t('productionOrderDetail.part.project') }}</span>
          <template v-if="lot?.project_number">
            <RouterLink
              :to="`/workspace/projects/${lot.project_id}`"
              class="field-value field-link"
              >{{ lot.project_number }}</RouterLink
            >
            <span v-if="lot.project_customer" class="field-sub">{{ lot.project_customer }}</span>
          </template>
          <span v-else class="field-value">{{ getEmptyPlaceholder() }}</span>
        </div>
        <div class="field">
          <span class="field-label">{{ t('productionOrderDetail.part.quantity') }}</span>
          <ProductionOrderPiecesCell class="field-value" :order="order" />
        </div>
        <div class="field">
          <span class="field-label">{{ t('productionOrderDetail.part.due') }}</span>
          <span class="field-value">{{ formatDateOrDash(lot?.required_delivery_date) }}</span>
        </div>
        <div class="field">
          <span class="field-label">{{ t('productionOrderDetail.part.material') }}</span>
          <span class="field-value">{{ order.made_item_material || getEmptyPlaceholder() }}</span>
        </div>
        <div class="field">
          <span class="field-label">{{ t('productionOrderDetail.part.source') }}</span>
          <ProductionOrderSourceCell
            class="field-value"
            :order="order"
            :lot="lot"
            @open-source="emit('open-source', $event)"
          />
        </div>
      </div>
    </div>
  </Panel>

  <FilePreviewDialog
    v-if="preview"
    v-model:visible="showPreview"
    :filename="preview.name"
    mime-type="image/*"
    :fetch-blob="preview.fetch"
  />
</template>

<style scoped lang="scss">
@use './orderDetailFields';

.part-layout {
  display: flex;
  gap: var(--space-4);
  align-items: flex-start;
}

.part-thumb {
  display: inline-flex;
  flex-shrink: 0;
  padding: 0;
  border: none;
  background: none;
  cursor: pointer;
}

.detail-grid {
  flex: 1;
  min-width: 0;
}

.link-button {
  padding: 0;
  border: none;
  background: none;
  font-family: inherit;
  text-align: left;
  color: inherit;
  cursor: pointer;

  &:hover {
    color: var(--p-primary-color);
    text-decoration: underline;
  }
}
</style>
