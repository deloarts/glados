import { describe, it, expect } from 'vitest'
import { defineComponent, h } from 'vue'
import { createPinia, setActivePinia } from 'pinia'

import { mountWithApp } from '@/test-utils/mountWithApp'
import { useProductionOrderTableFilters } from '../useProductionOrderTableFilters'
import { useProductionOrdersFiltersStore } from '../../stores/productionOrdersFiltersStore'

function mountFilters() {
  const pinia = createPinia()
  setActivePinia(pinia)
  let filters!: ReturnType<typeof useProductionOrderTableFilters>
  const Host = defineComponent({
    setup() {
      filters = useProductionOrderTableFilters()
      return () => h('div')
    },
  })
  mountWithApp(Host, { pinia })
  return { filters, store: useProductionOrdersFiltersStore() }
}

describe('useProductionOrderTableFilters', () => {
  it('splits the picked machines and pools onto their own store fields', () => {
    const { filters, store } = mountFilters()

    filters.workFilter.value = ['machine:3', 'pool:7', 'machine:5']

    expect(store.machineIds).toEqual([3, 5])
    expect(store.machinePoolIds).toEqual([7])
    expect(filters.workFilter.value).toEqual(['machine:3', 'machine:5', 'pool:7'])

    filters.workFilter.value = null as unknown as string[]
    expect(store.machineIds).toEqual([])
    expect(store.machinePoolIds).toEqual([])
  })

  it('searches the project number and the customer on their own', () => {
    const { filters, store } = mountFilters()

    filters.projectFilter.value = { project: 'P-1', customer: 'Acme' }

    expect(store.projectNumber).toBe('P-1')
    expect(store.customer).toBe('Acme')
  })

  it('searches the order number and the lot on their own', () => {
    const { filters, store } = mountFilters()

    filters.orderFilter.value = { order: 'PO-9', lot: 'L-2' }

    expect(store.orderNumber).toBe('PO-9')
    expect(store.lotNumber).toBe('L-2')
  })

  it('splits the picked methods into fabrication and inspection methods', () => {
    const { filters, store } = mountFilters()

    filters.methodFilter.value = ['fabrication:1', 'inspection:2']

    expect(store.fabricationMethodIds).toEqual([1])
    expect(store.inspectionMethodIds).toEqual([2])
  })
})
