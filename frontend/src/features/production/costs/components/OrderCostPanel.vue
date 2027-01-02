<script setup lang="ts">
/**
 * What the order cost by kind of work, with the rates it was charged with,
 * or what it is expected to cost while it is open. Without a cost it says
 * what is missing. The parent shows it only to a reader of costs.
 */
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { useSequencedFetch } from '@/core/composables/useSequencedFetch'
import { formatPrice } from '@/core/utils/currency'
import { formatISODate } from '@/core/utils/dates'
import { formatQuantity } from '@/core/utils/numbers'
import { formatHours } from '@/shared/utils/formatHours'
import { getProductionOrderCost } from '../api/getProductionOrderCost'

import type { ProductionOrderResponse } from '../../types/productionOrdersResponse'
import type { ProductionOrderCostResponse } from '../types/productionCosts'

const props = defineProps<{ order: ProductionOrderResponse }>()

const { t } = useI18n()

const result = ref<ProductionOrderCostResponse | null>(null)
const { run, failed } = useSequencedFetch(getProductionOrderCost)

// The order is replaced on every load, so a completion or a new assessment
// reads the cost again while the last one stays up.
watch(
  () => props.order,
  async (order, previous) => {
    if (previous?.id !== order.id) result.value = null
    const found = await run(order.id)
    if (found) result.value = found
  },
  { immediate: true },
)

const cost = computed(() => result.value?.cost ?? null)
const KINDS = ['setup', 'attended', 'unattended'] as const
const rows = computed(() => {
  const found = cost.value
  if (!found) return []
  return KINDS.map((kind) => ({ kind, ...found[kind] })).filter((row) => row.minutes > 0)
})
const minutes = computed(() => rows.value.reduce((sum, row) => sum + row.minutes, 0))

const rates = computed(() => {
  const found = cost.value
  if (!found) return []
  const lines: string[] = []
  if (found.machine_hourly !== null) {
    lines.push(
      t('production.costs.machineRate', {
        amount: formatPrice(found.machine_hourly),
        date: found.machine_rate_from ? formatISODate(found.machine_rate_from) : '',
      }),
    )
  }
  lines.push(
    t('production.costs.labourRate', {
      amount: formatPrice(found.labour_hourly),
      date: found.labour_rate_from ? formatISODate(found.labour_rate_from) : '',
      persons: formatQuantity(found.persons),
      share: formatQuantity(found.tending_load),
    }),
  )
  return lines
})

type Gap = ProductionOrderCostResponse['gaps'][number]

// An open order lacks a planned time, a completed one a booked time.
function gapText(gap: Gap): string {
  return gap === 'time' && isOpen.value
    ? t('production.costs.noPlannedTime')
    : t(`production.costs.gaps.${gap}`)
}

const isShown = computed(() => props.order.status !== 'canceled')
const isOpen = computed(() => props.order.status !== 'completed')
</script>

<template>
  <Panel
    v-if="isShown"
    :header="isOpen ? t('production.costs.expectedTitle') : t('production.costs.title')"
    data-testid="order-cost"
  >
    <div v-if="failed && !result" class="empty-note">
      {{ t('production.lots.detail.record.loadFailed') }}
    </div>
    <template v-else-if="cost">
      <table class="cost-table">
        <thead>
          <tr>
            <th scope="col">{{ t('production.costs.work') }}</th>
            <th scope="col">{{ t('production.costs.time') }}</th>
            <th scope="col">{{ t('production.costs.kinds.machine') }}</th>
            <th scope="col">{{ t('production.costs.kinds.labour') }}</th>
            <th scope="col">{{ t('production.costs.total') }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in rows" :key="row.kind">
            <th scope="row">{{ t(`production.costs.parts.${row.kind}`) }}</th>
            <td>{{ formatHours(row.minutes) }}</td>
            <td>{{ formatPrice(row.machine) }}</td>
            <td>{{ formatPrice(row.labour) }}</td>
            <td>{{ formatPrice(row.machine + row.labour) }}</td>
          </tr>
        </tbody>
        <tfoot>
          <tr>
            <th scope="row">{{ t('production.costs.total') }}</th>
            <td>{{ formatHours(minutes) }}</td>
            <td>{{ formatPrice(cost.machine) }}</td>
            <td>{{ formatPrice(cost.labour) }}</td>
            <td data-testid="order-cost-total">{{ formatPrice(cost.total) }}</td>
          </tr>
        </tfoot>
      </table>
      <div class="cost-notes">
        <p v-for="line in rates" :key="line">{{ line }}</p>
        <p v-if="!cost.is_actual">{{ t('production.costs.expectedHint') }}</p>
        <p v-else-if="cost.split_estimated">{{ t('production.costs.splitEstimated') }}</p>
      </div>
    </template>
    <div v-else-if="result" class="cost-notes" data-testid="order-cost-gaps">
      <p v-for="gap in result.gaps" :key="gap">{{ gapText(gap) }}</p>
      <p v-if="result.gaps.length === 0">{{ t('production.costs.pending') }}</p>
    </div>
    <Skeleton v-else height="6rem" />
  </Panel>
</template>

<style scoped lang="scss">
@use './costTable';
</style>
