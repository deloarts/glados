/** Production order file attachments, built from the shared files factory. */
import { createFilesApi } from '@/shared/api/createFilesApi'

import type {
  ProductionOrderFile,
  ProductionOrderFileCategory,
} from '../types/productionOrdersResponse'

export const productionOrderFilesApi = createFilesApi<{
  file: ProductionOrderFile
  category: ProductionOrderFileCategory
}>('productionOrder')
