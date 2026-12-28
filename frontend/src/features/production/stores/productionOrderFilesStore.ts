import { LiveResource } from '@/core/realtime/resources'
import { createFilesStore } from '@/core/stores/createFilesStore'

import { getProductionOrderFiles } from '../api/getProductionOrderFiles'
import { getProductionOrderFilesForItems } from '../api/getProductionOrderFilesForItems'
import { uploadProductionOrderFile } from '../api/uploadProductionOrderFile'
import { deleteProductionOrderFile } from '../api/deleteProductionOrderFile'
import type { ProductionOrderFile, ProductionOrderFileCategory } from '../types/productionOrdersResponse'

export const useProductionOrderFilesStore = createFilesStore<
  ProductionOrderFile,
  ProductionOrderFileCategory
>('productionOrderFiles', {
  getForItems: getProductionOrderFilesForItems,
  getForItem: getProductionOrderFiles,
  upload: uploadProductionOrderFile,
  remove: deleteProductionOrderFile,
  itemIdOf: (file) => file.production_order_id,
  // measurement_report accumulates: a lab can attach more than one report
  // to the same completion.
  singletonCategories: [],
  liveResource: LiveResource.PRODUCTION_ORDERS,
})
