import { computed, type Ref } from 'vue'
import { storeToRefs } from 'pinia'
import { useI18n } from 'vue-i18n'

import { useFabricationMethodsStore } from '@/features/fabrication-methods'
import { useInspectionMethodsStore } from '@/features/inspection-methods'
import { useDateRangeFilter } from '@/shared/composables/useDateRangeFilter'
import { useNumberRangeFilter } from '@/shared/composables/useNumberRangeFilter'
import { localizeLabel } from '@/shared/utils/localizeLabel'
import { useProductionQueueStore } from '../../stores/productionQueueStore'
import { LOT_PRIORITIES } from '../../utils/lotStatus'
import {
  useProductionOrdersFiltersStore,
  type ProductionOrderReadyState,
} from '../stores/productionOrdersFiltersStore'

import type { ProductionOrderStatus } from '../../types/productionOrdersResponse'

const STATUSES: ProductionOrderStatus[] = ['queued', 'in_progress', 'paused', 'completed', 'canceled']
const READY_STATES: ProductionOrderReadyState[] = ['running', 'ready', 'not_ready']
const READY_STATE_LABEL: Record<ProductionOrderReadyState, string> = {
  running: 'productionOrders.ready.running',
  ready: 'productionOrders.ready.ready',
  not_ready: 'productionOrders.ready.notReady',
}

interface PickerGroup {
  label: string
  items: { value: string; label: string }[]
}

/**
 * Two id lists of the store behind one grouped picker, each id carrying its
 * list's prefix, so a machine and a pool, or a fabrication and an
 * inspection method, can share one MultiSelect.
 */
function prefixedPicker(lists: { prefix: string; ids: Ref<number[]> }[]) {
  return computed<string[]>({
    get: () => lists.flatMap(({ prefix, ids }) => ids.value.map((id) => `${prefix}${id}`)),
    set: (values: string[] | null) => {
      const picked = values ?? []
      for (const { prefix, ids } of lists) {
        ids.value = picked
          .filter((v) => v.startsWith(prefix))
          .map((v) => Number(v.slice(prefix.length)))
      }
    },
  })
}

/**
 * Two text fields of the store behind one TextFieldsFilter, keyed as the
 * filter's fields are.
 */
function textFields(fields: Record<string, Ref<string>>) {
  return computed({
    get: () => Object.fromEntries(Object.entries(fields).map(([key, ref]) => [key, ref.value])),
    set: (value: Record<string, string>) => {
      for (const [key, ref] of Object.entries(fields)) ref.value = value[key] ?? ''
    },
  })
}

/**
 * The column filters of the production orders list, bound to the filters
 * store. A column whose cell shows two values searches each on its own
 * through one combined filter, as the lots list does: the order and its
 * lot, the project and its customer, the item's part number and article
 * name, the source's two lines, the machines and the pools, and the
 * fabrication and inspection methods.
 */
export function useProductionOrderTableFilters() {
  const { t } = useI18n()
  const queueStore = useProductionQueueStore()
  const fabricationMethodsStore = useFabricationMethodsStore()
  const inspectionMethodsStore = useInspectionMethodsStore()
  const store = storeToRefs(useProductionOrdersFiltersStore())

  const statusOptions = computed(() =>
    STATUSES.map((value) => ({ value, label: t(`productionQueue.status.${value}`) })),
  )
  const priorityOptions = computed(() =>
    LOT_PRIORITIES.map((value) => ({ value, label: t(`productionQueue.priority.${value}`) })),
  )
  const stateOptions = computed(() =>
    READY_STATES.map((value) => ({ value, label: t(READY_STATE_LABEL[value]) })),
  )

  const orderFilterFields = computed(() => [
    { key: 'order', label: t('productionOrders.filters.orderNumber') },
    { key: 'lot', label: t('productionOrders.filters.lot') },
  ])
  const orderFilter = textFields({ order: store.orderNumber, lot: store.lotNumber })

  const projectFilterFields = computed(() => [
    { key: 'project', label: t('productionOrders.filters.project') },
    { key: 'customer', label: t('productionOrders.filters.customer') },
  ])
  const projectFilter = textFields({ project: store.projectNumber, customer: store.customer })

  const itemFilterFields = computed(() => [
    { key: 'partNumber', label: t('production.lots.filters.partNumber') },
    { key: 'articleName', label: t('production.lots.filters.articleName') },
  ])
  const itemFilter = textFields({
    partNumber: store.itemPartNumber,
    articleName: store.itemArticleName,
  })

  const sourceFilterFields = computed(() => [
    { key: 'dimension', label: t('production.lots.filters.dimension') },
    { key: 'type', label: t('production.lots.filters.type') },
  ])
  const sourceFilter = textFields({ dimension: store.sourceDimension, type: store.sourceType })

  const workOptions = computed<PickerGroup[]>(() => [
    {
      label: t('productionOrders.filters.machines'),
      items: queueStore.machines.map((m) => ({ value: `machine:${m.id}`, label: m.internal_name })),
    },
    {
      label: t('productionOrders.filters.pools'),
      items: queueStore.machinePools.map((p) => ({ value: `pool:${p.id}`, label: p.name })),
    },
  ])
  const workFilter = prefixedPicker([
    { prefix: 'machine:', ids: store.machineIds },
    { prefix: 'pool:', ids: store.machinePoolIds },
  ])

  const methodOptions = computed<PickerGroup[]>(() => [
    {
      label: t('production.lots.filters.fabricationMethods'),
      items: fabricationMethodsStore.activeItems.map((m) => ({
        value: `fabrication:${m.id}`,
        label: localizeLabel(m.name),
      })),
    },
    {
      label: t('production.lots.filters.inspectionMethods'),
      items: inspectionMethodsStore.activeItems.map((m) => ({
        value: `inspection:${m.id}`,
        label: localizeLabel(m.name),
      })),
    },
  ])
  const methodFilter = prefixedPicker([
    { prefix: 'fabrication:', ids: store.fabricationMethodIds },
    { prefix: 'inspection:', ids: store.inspectionMethodIds },
  ])

  // The pickers load their options the first time one opens, so a list
  // nobody filters never pays for the catalogues.
  function ensureMachinesLoaded(): void {
    if (queueStore.machines.length === 0) void queueStore.fetchMachines().catch(() => {})
    if (queueStore.machinePools.length === 0) void queueStore.fetchMachinePools().catch(() => {})
  }
  function ensureMethodsLoaded(): void {
    if (fabricationMethodsStore.items.length === 0) void fabricationMethodsStore.refresh()
    if (inspectionMethodsStore.items.length === 0) void inspectionMethodsStore.refresh()
  }

  return {
    statusOptions,
    priorityOptions,
    stateOptions,
    orderFilterFields,
    orderFilter,
    projectFilterFields,
    projectFilter,
    itemFilterFields,
    itemFilter,
    sourceFilterFields,
    sourceFilter,
    workOptions,
    workFilter,
    methodOptions,
    methodFilter,
    ensureMachinesLoaded,
    ensureMethodsLoaded,
    quantityRange: useNumberRangeFilter(store.quantityMin, store.quantityMax),
    estimatedRange: useNumberRangeFilter(store.estimatedMinutesMin, store.estimatedMinutesMax),
    plannedStartRange: useDateRangeFilter(store.plannedStartFrom, store.plannedStartTo),
    plannedEndRange: useDateRangeFilter(store.plannedEndFrom, store.plannedEndTo),
  }
}
