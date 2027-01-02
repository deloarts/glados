<script setup lang="ts">
// What the lot cost so far by kind of cost, what its open orders are
// expected to add, and the purchases behind the material and the external
// work. The parent offers it only to a reader of costs.
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { useSequencedFetch } from '@/core/composables/useSequencedFetch'
import { formatPrice } from '@/core/utils/currency'
import { formatQuantity } from '@/core/utils/numbers'
import { getLotCost } from '../../../costs/api/getLotCost'

import type { LotCostResponse, LotPurchaseResponse } from '../../../costs/types/productionCosts'
import type { LotResponse } from '../../../types/productionLotsResponse'

const props = defineProps<{ lot: LotResponse }>()

const { t } = useI18n()

const cost = ref<LotCostResponse | null>(null)
const { run, failed } = useSequencedFetch(getLotCost)
watch(
  () => props.lot,
  async (lot, previous) => {
    if (previous?.id !== lot.id) cost.value = null
    const found = await run(lot.id)
    if (found) cost.value = found
  },
  { immediate: true },
)

// Null stands for a cost nobody knows yet. Shown as zero it would read as free.
const rows = computed(() => {
  const found = cost.value
  if (!found) return []
  const bought = (kind: LotPurchaseResponse['kind']) =>
    found[kind] === 0 && found.purchases.some((p) => p.kind === kind && p.amount === null)
      ? null
      : found[kind]
  const worked = (amount: number) => (amount === 0 && found.uncosted_orders > 0 ? null : amount)
  const expected = (amount: number) =>
    amount === 0 && found.open.unknown_orders > 0 ? null : amount
  return [
    { kind: 'material', soFar: bought('material'), expected: undefined },
    { kind: 'external_work', soFar: bought('external_work'), expected: undefined },
    { kind: 'machine', soFar: worked(found.machine), expected: expected(found.open.machine) },
    { kind: 'labour', soFar: worked(found.labour), expected: expected(found.open.labour) },
  ] as const
})
const hasOpenOrders = computed(() => (cost.value?.open.orders ?? 0) > 0)
// The open orders the expected sum is made of.
const expectedOrders = computed(() =>
  cost.value ? cost.value.open.orders - cost.value.open.unknown_orders : 0,
)

const notes = computed(() => {
  const found = cost.value
  if (!found) return []
  const lines: string[] = []
  if (found.missing > 0) {
    lines.push(t('production.costs.missing', { count: found.missing }, found.missing))
  }
  if (found.uncosted_orders > 0) {
    lines.push(
      t('production.costs.uncostedOrders', { count: found.uncosted_orders }, found.uncosted_orders),
    )
  }
  if (found.open.unknown_orders > 0) {
    lines.push(
      t(
        'production.costs.unknownOpenOrders',
        { count: found.open.unknown_orders },
        found.open.unknown_orders,
      ),
    )
  }
  return lines
})
</script>

<template>
  <Panel
    :header="t('production.costs.title')"
    :pt="{ header: { 'data-testid': 'record-card-header' } }"
  >
    <div class="card-scroll-body">
      <div v-if="failed && !cost" class="empty-note">
        {{ t('production.lots.detail.record.loadFailed') }}
      </div>
      <Skeleton v-else-if="!cost" height="8rem" />
      <div v-else class="lot-costs">
        <Message v-if="notes.length > 0" severity="warn" :closable="false" data-testid="lot-cost-notes">
          <div v-for="note in notes" :key="note">{{ note }}</div>
        </Message>

        <div>
          <table class="cost-table">
            <thead>
              <tr>
                <th scope="col">{{ t('production.costs.kind') }}</th>
                <th scope="col">{{ t('production.costs.soFar') }}</th>
                <th v-if="hasOpenOrders" scope="col">{{ t('production.costs.stillExpected') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in rows" :key="row.kind">
                <th scope="row">{{ t(`production.costs.kinds.${row.kind}`) }}</th>
                <td>{{ formatPrice(row.soFar) }}</td>
                <td v-if="hasOpenOrders">
                  {{ row.expected === undefined ? '' : formatPrice(row.expected) }}
                </td>
              </tr>
            </tbody>
            <tfoot>
              <tr>
                <th scope="row">{{ t('production.costs.total') }}</th>
                <td data-testid="lot-cost-total">{{ formatPrice(cost.total) }}</td>
                <td v-if="hasOpenOrders" data-testid="lot-cost-expected">
                  {{ formatPrice(expectedOrders > 0 ? cost.open.total : null) }}
                </td>
              </tr>
            </tfoot>
          </table>
          <div class="cost-notes">
            <p v-if="cost.per_piece !== null" data-testid="lot-cost-per-piece">
              {{
                t('production.costs.perGoodPiece', {
                  amount: formatPrice(cost.per_piece),
                  pieces: formatQuantity(cost.good_pieces),
                })
              }}
            </p>
            <p v-if="cost.estimated">{{ t('production.costs.partlyEstimated') }}</p>
            <p v-if="expectedOrders > 0">
              {{ t('production.costs.openOrdersHint', { count: expectedOrders }, expectedOrders) }}
            </p>
          </div>
        </div>

        <DataTable v-if="cost.purchases.length > 0" :value="cost.purchases" size="small">
          <Column :header="t('production.costs.purchase')">
            <template #body="{ data }">{{ (data as LotPurchaseResponse).name }}</template>
          </Column>
          <Column :header="t('production.costs.kind')">
            <template #body="{ data }">{{
              t(`production.costs.kinds.${(data as LotPurchaseResponse).kind}`)
            }}</template>
          </Column>
          <Column :header="t('production.costs.quantity')">
            <template #body="{ data }">
              {{ formatQuantity((data as LotPurchaseResponse).quantity) }}
              {{ (data as LotPurchaseResponse).unit }}
            </template>
          </Column>
          <Column :header="t('production.costs.source')">
            <template #body="{ data }">
              <RouterLink
                v-if="(data as LotPurchaseResponse).order_id !== null"
                :to="`/procurement/orders/${(data as LotPurchaseResponse).order_id}`"
                >{{ t(`production.costs.basis.${(data as LotPurchaseResponse).basis}`) }}</RouterLink
              >
              <template v-else>{{
                t(`production.costs.basis.${(data as LotPurchaseResponse).basis}`)
              }}</template>
            </template>
          </Column>
          <Column :header="t('production.costs.amount')" class="amount">
            <template #body="{ data }">{{
              formatPrice((data as LotPurchaseResponse).amount)
            }}</template>
          </Column>
        </DataTable>
      </div>
    </div>
  </Panel>
</template>

<style scoped lang="scss">
@use '../../../costs/components/costTable';

.lot-costs {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

:deep(.amount) {
  font-variant-numeric: tabular-nums;
}
</style>
