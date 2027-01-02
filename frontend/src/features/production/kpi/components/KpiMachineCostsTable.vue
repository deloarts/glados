<script setup lang="ts">
// What the orders completed in the period cost per machine and month, with
// the machine and the staff apart below each sum.
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import { formatPrice } from '@/core/utils/currency'
import { localeTag } from '@/core/utils/dates'
import EmptyState from '@/shared/components/EmptyState.vue'
import SectionCard from '@/shared/components/resource-view/SectionCard.vue'

import type { MachineCostResponse, MachineCostsResponse } from '../../costs/types/productionCosts'

const props = defineProps<{ costs: MachineCostsResponse | null }>()

const { t } = useI18n()

const hint = computed(() => {
  const open = props.costs?.uncosted_orders ?? 0
  return open > 0
    ? `${t('productionKpi.machineCosts.hint')} ${t('productionKpi.machineCosts.uncosted', { count: open }, open)}`
    : t('productionKpi.machineCosts.hint')
})

function monthLabel(month: string): string {
  const [year, index] = month.split('-').map(Number) as [number, number]
  return new Intl.DateTimeFormat(localeTag(), { month: 'short', year: 'numeric' }).format(
    new Date(year, index - 1, 1),
  )
}

function inMonth(row: MachineCostResponse, month: string) {
  return row.months.find((m) => m.month === month) ?? null
}
</script>

<template>
  <SectionCard :title="t('productionKpi.machineCosts.title')" :hint="hint" flush fill>
    <DataTable :value="costs?.rows ?? []" size="small" scrollable scroll-height="flex">
      <Column :header="t('productionKpi.machineCosts.machine')" frozen>
        <template #body="{ data }">{{
          (data as MachineCostResponse).machine_name ?? t('productionKpi.machineCosts.noMachine')
        }}</template>
      </Column>
      <Column :header="t('productionKpi.machineCosts.total')">
        <template #body="{ data }">
          <div class="sum">{{ formatPrice((data as MachineCostResponse).total) }}</div>
          <div class="parts">
            {{ formatPrice((data as MachineCostResponse).machine) }} +
            {{ formatPrice((data as MachineCostResponse).labour) }}
          </div>
        </template>
      </Column>
      <Column v-for="month in costs?.months ?? []" :key="month" :header="monthLabel(month)">
        <template #body="{ data }">
          <template v-if="inMonth(data as MachineCostResponse, month)">
            <div>{{ formatPrice(inMonth(data as MachineCostResponse, month)!.total) }}</div>
            <div class="parts">
              {{ formatPrice(inMonth(data as MachineCostResponse, month)!.machine) }} +
              {{ formatPrice(inMonth(data as MachineCostResponse, month)!.labour) }}
            </div>
          </template>
        </template>
      </Column>
      <template #empty>
        <EmptyState :message="t('productionKpi.machineCosts.empty')" />
      </template>
    </DataTable>
  </SectionCard>
</template>

<style scoped lang="scss">
.sum {
  font-weight: 600;
}

.parts {
  font-size: var(--font-size-xs);
  color: var(--p-text-muted-color);
  white-space: nowrap;
}
</style>
