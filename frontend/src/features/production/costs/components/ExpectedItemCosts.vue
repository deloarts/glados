<script setup lang="ts">
/**
 * What a made item would cost if a lot of it were made today, for a quantity
 * the reader picks: every run of its work plan with the machine or supplier
 * it is charged for, the raw material, and the sum. What nobody knows the
 * cost of is named. The parent shows it only to a reader of costs.
 */
import { computed, ref, useId, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { useSequencedFetch } from '@/core/composables/useSequencedFetch'
import { formatPrice } from '@/core/utils/currency'
import { formatQuantity } from '@/core/utils/numbers'
import EmptyState from '@/shared/components/EmptyState.vue'
import { formatHours } from '@/shared/utils/formatHours'
import { localizeLabel } from '@/shared/utils/localizeLabel'

import { getExpectedMadeItemCost } from '../api/getExpectedMadeItemCost'

import type { ExpectedMadeItemCostResponse, ExpectedRunResponse } from '../types/productionCosts'

const MAX_QUANTITY = 1_000_000

const props = defineProps<{
  itemId: number
  /** The quantity to start with, such as that of the last lot. */
  startQuantity: number
  /** Reads the costs again when it changes, such as the item after a reload. */
  refreshOn?: unknown
}>()

const { t } = useI18n()
const uid = useId()

const quantity = ref<number | null>(props.startQuantity)
const cost = ref<ExpectedMadeItemCostResponse | null>(null)
const { run, failed } = useSequencedFetch(getExpectedMadeItemCost)

watch(
  [() => props.itemId, quantity, () => props.refreshOn],
  async ([itemId, pieces], [previousId]) => {
    if (itemId !== previousId) cost.value = null
    if (pieces === null) return
    const found = await run(itemId, pieces)
    if (found) cost.value = found
  },
  { immediate: true },
)

function runName(held: ExpectedRunResponse): string {
  return held.steps.map((name) => localizeLabel(name)).join(', ')
}

function runPlace(held: ExpectedRunResponse): string {
  if (held.external) return t('production.costs.expected.external')
  return held.machine_name ?? (held.gaps.includes('machine') ? '-' : t('production.costs.expected.byHand'))
}

function runTotal(held: ExpectedRunResponse): number | null {
  if (held.external) return held.external_work
  return held.machine === null || held.labour === null ? null : held.machine + held.labour
}

const notes = computed(() => {
  const found = cost.value
  if (!found) return []
  const lines = found.runs.flatMap((held) => {
    const work = runName(held)
    if (held.external && held.external_work === null) {
      return [t('production.costs.expected.neverBought', { work })]
    }
    return held.gaps.map((gap) =>
      t(`production.costs.expected.gaps.${gap}`, { work, machine: held.machine_name ?? '' }),
    )
  })
  if (found.purchase && found.purchase.amount === null) {
    lines.push(t('production.costs.expected.materialUnknown', { name: found.purchase.name }))
  }
  return [...new Set(lines)]
})
</script>

<template>
  <div class="expected">
    <div class="head">
      <div class="quantity">
        <label :for="`${uid}-quantity`">{{ t('production.costs.expected.quantity') }}</label>
        <InputNumber
          v-model="quantity"
          :input-id="`${uid}-quantity`"
          :min="1"
          :max="MAX_QUANTITY"
          :max-fraction-digits="0"
          size="small"
          show-buttons
          data-testid="expected-quantity"
        />
      </div>
      <dl v-if="cost && cost.runs.length > 0" class="figure">
        <dt>{{ t('production.costs.expected.perPiece') }}</dt>
        <dd data-testid="expected-per-piece">{{ formatPrice(cost.per_piece) }}</dd>
      </dl>
    </div>

    <p v-if="failed" class="cost-notes">{{ t('production.lots.detail.record.loadFailed') }}</p>
    <Skeleton v-else-if="!cost" height="8rem" />
    <EmptyState
      v-else-if="cost.runs.length === 0"
      :message="t('production.costs.expected.noWorkPlan')"
    />
    <template v-else>
      <Message v-if="notes.length > 0" severity="warn" :closable="false" data-testid="expected-notes">
        <div>{{ t('production.costs.expected.incomplete') }}</div>
        <div v-for="note in notes" :key="note">{{ note }}</div>
      </Message>

      <div class="table-scroll">
        <table class="cost-table" data-testid="expected-table">
          <thead>
            <tr>
              <th scope="col">{{ t('production.costs.work') }}</th>
              <th scope="col" class="text">{{ t('production.costs.expected.where') }}</th>
              <th scope="col" class="time">{{ t('production.costs.parts.setup') }}</th>
              <th scope="col" class="time">{{ t('production.costs.expected.processing') }}</th>
              <th scope="col">{{ t('production.costs.kinds.machine') }}</th>
              <th scope="col">{{ t('production.costs.kinds.labour') }}</th>
              <th scope="col">{{ t('production.costs.total') }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(held, index) in cost.runs" :key="index">
              <th scope="row">{{ runName(held) }}</th>
              <td class="text">{{ runPlace(held) }}</td>
              <td class="time">{{ held.setup_minutes === null ? '' : formatHours(held.setup_minutes) }}</td>
              <td class="time">
                {{ held.processing_minutes === null ? '' : formatHours(held.processing_minutes) }}
              </td>
              <td>{{ held.external ? '' : formatPrice(held.machine) }}</td>
              <td>{{ held.external ? '' : formatPrice(held.labour) }}</td>
              <td>{{ formatPrice(runTotal(held)) }}</td>
            </tr>
            <tr v-if="cost.purchase">
              <th scope="row">{{ t('production.costs.kinds.material') }}</th>
              <td class="text">{{ cost.purchase.name }}</td>
              <td class="time" />
              <td class="time" />
              <td />
              <td />
              <td>{{ formatPrice(cost.purchase.amount) }}</td>
            </tr>
          </tbody>
          <tfoot>
            <tr>
              <th scope="row">
                {{ t('production.costs.expected.totalFor', { pieces: formatQuantity(cost.quantity) }) }}
              </th>
              <td />
              <td class="time" />
              <td class="time" />
              <td>{{ formatPrice(cost.machine) }}</td>
              <td>{{ formatPrice(cost.labour) }}</td>
              <td data-testid="expected-total">{{ formatPrice(cost.total) }}</td>
            </tr>
          </tfoot>
        </table>
      </div>
      <div class="cost-notes">
        <p>{{ t('production.costs.expected.hint') }}</p>
        <p v-if="!cost.purchase">{{ t('production.costs.expected.noMaterial') }}</p>
      </div>
    </template>
  </div>
</template>

<style scoped lang="scss">
@use './costTable';

.expected {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
  min-width: 0;
}

.head {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: var(--space-4) var(--space-6);
}

.quantity {
  display: flex;
  flex-direction: column;
  gap: var(--space-1);
  font-size: var(--font-size-sm);
  color: var(--p-text-muted-color);
}

.figure {
  margin: 0;

  dt {
    font-size: var(--font-size-sm);
    color: var(--p-text-muted-color);
  }

  dd {
    margin: 0;
    font-size: var(--font-size-xl);
    font-weight: 600;
  }
}

.table-scroll {
  overflow-x: auto;
}

.cost-table {
  max-width: 64rem;

  .text {
    text-align: left;
  }

  @media (max-width: $bp-sm) {
    .time {
      display: none;
    }

    :is(th, td) {
      padding-inline: var(--space-1);
    }
  }
}
</style>
