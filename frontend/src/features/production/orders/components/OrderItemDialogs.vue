<script setup lang="ts">
// The detail dialogs of the items an order links to: the made item it
// produces and the item its lot is made from. The orders list and the
// order's page mount it once and open the dialogs through its exposed
// functions, so no row carries dialogs of its own.
import { MadeItemDetailDialog, useMadeItemDetail } from '@/features/made-items'
import { SourceItemDetailDialog, useSourceItemDetail } from '@/features/source-items'
import { BoughtItemDetailDialog, useBoughtItemDetail } from '@/features/bought-items'
import { useErrorToast } from '@/core/composables/useErrorToast'
import { useI18n } from 'vue-i18n'

import type { LotResponse } from '../../types/productionLotsResponse'

const { t } = useI18n()
const { withErrorToast } = useErrorToast()
const {
  detailItem: madeItem,
  showDetail: showMadeItem,
  openDetailById: loadMadeItem,
} = useMadeItemDetail()
const {
  detailItem: sourceItem,
  showDetail: showSourceItem,
  openDetailById: loadSourceItem,
} = useSourceItemDetail()
const {
  detailItem: boughtItem,
  showDetail: showBoughtItem,
  openDetailById: loadBoughtItem,
} = useBoughtItemDetail()

async function openMadeItem(id: number): Promise<void> {
  await withErrorToast(() => loadMadeItem(id), {
    summary: t('productionOrders.itemLoadError'),
  })
}

// A lot is made from a source item, another made item or a bought item.
async function openLotSource(lot: LotResponse): Promise<void> {
  const { source_item_id: sourceId, source_made_item_id: madeId, source_bought_item_id: boughtId } = lot
  await withErrorToast(
    async () => {
      if (sourceId !== null) await loadSourceItem(sourceId)
      else if (madeId !== null) await loadMadeItem(madeId)
      else if (boughtId !== null) await loadBoughtItem(boughtId)
    },
    { summary: t('productionOrders.itemLoadError') },
  )
}

defineExpose({ openMadeItem, openLotSource })
</script>

<template>
  <MadeItemDetailDialog v-model:visible="showMadeItem" :item="madeItem" />
  <SourceItemDetailDialog v-model:visible="showSourceItem" :item="sourceItem" />
  <BoughtItemDetailDialog v-model:visible="showBoughtItem" :item="boughtItem" />
</template>
