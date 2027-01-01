import { fetchAllPages } from '@/core/api/fetchAllPages'
import { getCalculations } from './getCalculations'

/**
 * How many calculations of a product refer to each of its devices, by device
 * id. A device without one is left out of the map.
 */
export async function countCalculationsByDevice(productId: number): Promise<Map<number, number>> {
  const calculations = await fetchAllPages((page) =>
    getCalculations({ related_product_id: productId, ...page }),
  )
  const counts = new Map<number, number>()
  for (const c of calculations) {
    if (c.product_device_id !== null) counts.set(c.product_device_id, (counts.get(c.product_device_id) ?? 0) + 1)
  }
  return counts
}
