<script setup lang="ts">
import { ref } from 'vue'

import PageLayout from '@/shared/components/resource-view/PageLayout.vue'
import DeferredTable from '@/shared/components/resource-view/DeferredTable.vue'
import { useProductionMachinesStore } from '../stores/productionMachinesStore'
import ProductionMachinesControls from '../components/ProductionMachinesControls.vue'
import ProductionMachinesViews from '../components/ProductionMachinesViews.vue'
import ProductionMachinesTable from '../components/ProductionMachinesTable.vue'
import ProductionMachineFormDialog from '../components/ProductionMachineFormDialog.vue'
import MachineCalendarDialog from '../components/MachineCalendarDialog.vue'
import MachinePlanningDialog from '../components/MachinePlanningDialog.vue'
import DefaultCalendarDialog from '../components/DefaultCalendarDialog.vue'
import MachineDowntimeFormDialog from '../components/MachineDowntimeFormDialog.vue'
import MachineDowntimesDialog from '../components/MachineDowntimesDialog.vue'
import CostRatesDialog from '../components/CostRatesDialog.vue'

import type { ProductionMachineResponse } from '../types/productionMachinesResponse'

const tableRef = ref<InstanceType<typeof ProductionMachinesTable> | null>(null)
const machinesStore = useProductionMachinesStore()
const showFormDialog = ref(false)
const editingMachine = ref<ProductionMachineResponse | null>(null)
const showCalendarDialog = ref(false)
const calendarMachine = ref<ProductionMachineResponse | null>(null)
const showDefaultCalendarDialog = ref(false)
const showPlanningDialog = ref(false)
const planningMachine = ref<ProductionMachineResponse | null>(null)
const showDowntimeFormDialog = ref(false)
const downtimeMachine = ref<ProductionMachineResponse | null>(null)
const showDowntimesDialog = ref(false)
const showCostRatesDialog = ref(false)
// None shows the labour rates.
const costRatesMachine = ref<ProductionMachineResponse | null>(null)

function openCreate(): void {
  editingMachine.value = null
  showFormDialog.value = true
}

function openEdit(machine: ProductionMachineResponse): void {
  editingMachine.value = machine
  showFormDialog.value = true
}

function openCalendar(machine: ProductionMachineResponse): void {
  calendarMachine.value = machine
  showCalendarDialog.value = true
}

function openPlanning(machine: ProductionMachineResponse): void {
  planningMachine.value = machine
  showPlanningDialog.value = true
}

function openAddDowntime(machine: ProductionMachineResponse): void {
  downtimeMachine.value = machine
  showDowntimeFormDialog.value = true
}

function openCostRates(machine: ProductionMachineResponse | null): void {
  costRatesMachine.value = machine
  showCostRatesDialog.value = true
}

function onSaved(): void {
  tableRef.value?.refresh()
}
</script>

<template>

  <PageLayout>
    <template #controls>
      <ProductionMachinesControls
        @create="openCreate"
        @default-calendar="showDefaultCalendarDialog = true"
        @downtimes="showDowntimesDialog = true"
        @labour-rates="openCostRates(null)"
      />
    </template>
    <template #views>
      <ProductionMachinesViews />
    </template>

    <DeferredTable :loading="machinesStore.loading" :empty="machinesStore.items.length === 0">
      <ProductionMachinesTable
        ref="tableRef"
        @edit="openEdit"
        @manage-calendar="openCalendar"
        @manage-planning="openPlanning"
        @add-downtime="openAddDowntime"
        @manage-cost-rates="openCostRates"
      />
    </DeferredTable>
  </PageLayout>

  <ProductionMachineFormDialog
    v-model:visible="showFormDialog"
    :machine="editingMachine"
    @saved="onSaved"
  />
  <MachineCalendarDialog v-model:visible="showCalendarDialog" :machine="calendarMachine" />
  <MachinePlanningDialog v-model:visible="showPlanningDialog" :machine="planningMachine" />
  <DefaultCalendarDialog v-model:visible="showDefaultCalendarDialog" />
  <MachineDowntimeFormDialog
    v-model:visible="showDowntimeFormDialog"
    :machine="downtimeMachine"
    @saved="onSaved"
  />
  <MachineDowntimesDialog v-model:visible="showDowntimesDialog" />
  <CostRatesDialog
    v-model:visible="showCostRatesDialog"
    :machine="costRatesMachine"
    @changed="tableRef?.refreshCosts()"
  />
</template>
