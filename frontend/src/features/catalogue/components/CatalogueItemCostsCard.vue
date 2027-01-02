<script setup lang="ts">
// What a made item cost: the cost per good piece over its finished lots by
// kind of cost, its engineering apart from that, and every lot. What nobody
// knows the cost of is named, so a sum is never read as complete when it is
// not. A second view shows what the item would cost if it were made today.
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { storeToRefs } from 'pinia'
import type { DataTableRowClickEvent } from 'openvue/datatable'

import { useLayoutStore } from '@/core/stores/layoutStore'
import { formatPrice } from '@/core/utils/currency'
import { formatDateOrDash } from '@/core/utils/dates'
import { formatQuantity } from '@/core/utils/numbers'
import { ExpectedItemCosts, lotStatusSeverity } from '@/features/production'
import EmptyState from '@/shared/components/EmptyState.vue'
import { formatHours } from '@/shared/utils/formatHours'

import type { MadeItemCostResponse, MadeItemLotCostResponse } from '@/features/production'
import type { MadeItemResponse } from '@/features/made-items'

const props = defineProps<{
  item: MadeItemResponse
  cost: MadeItemCostResponse | null
  loading: boolean
  error: boolean
}>()

const emit = defineEmits<{ 'open-lot': [id: number] }>()

const { t } = useI18n()
const { isTableGridlinesEnabled, isTableStripedEnabled } = storeToRefs(useLayoutStore())

const view = ref<'real' | 'expected'>('real')
const views = computed(() => [
  { value: 'real', label: t('catalogue.itemDetail.costs.real') },
  { value: 'expected', label: t('catalogue.itemDetail.costs.expected') },
])
// The lots come newest first.
const lastQuantity = computed(() => Math.max(1, Math.round(props.cost?.lots[0]?.quantity ?? 1)))
// New rates or prices reload the real costs, and an edited work plan the item.
const refreshOn = computed(() => [props.item, props.cost])

const KINDS = ['material', 'external_work', 'machine', 'labour'] as const
type Kind = (typeof KINDS)[number]

// A lot's cost of one kind, or null when nothing of it is known yet. Shown
// as zero it would read as free.
function lotKindCost(lot: MadeItemLotCostResponse, kind: Kind): number | null {
  if (lot[kind] !== 0) return lot[kind]
  const unknown =
    kind === 'machine' || kind === 'labour'
      ? lot.uncosted_orders > 0
      : lot.purchases.some((p) => p.kind === kind && p.amount === null)
  return unknown ? null : 0
}

// The lots the backend sums up.
const FINISHED = new Set<MadeItemLotCostResponse['status']>(['completed', 'scrapped'])

const finished = computed(() => props.cost?.finished ?? null)
const engineering = computed(() => props.cost?.engineering ?? null)
const engineeringAmount = computed(() => {
  const held = engineering.value
  return held && (held.amount > 0 || held.uncosted_minutes === 0) ? held.amount : null
})

const breakdown = computed(() => {
  const sums = finished.value
  if (!sums) return []
  const lots = (props.cost?.lots ?? []).filter((lot) => FINISHED.has(lot.status))
  return KINDS.map((kind) => {
    const unknown = sums[kind] === 0 && lots.some((lot) => lotKindCost(lot, kind) === null)
    const total = unknown ? null : sums[kind]
    return {
      kind,
      total,
      perPiece: total !== null && sums.good_pieces > 0 ? Math.round(total / sums.good_pieces) : null,
    }
  })
})

// One sentence per reason why a sum may be too low or rests on an estimate.
const notes = computed(() => {
  const sums = finished.value
  if (!sums || !engineering.value) return []
  const found: string[] = []
  if (sums.missing > 0) {
    found.push(t('catalogue.itemDetail.costs.missing', { count: sums.missing }, sums.missing))
  }
  if (sums.uncosted_orders > 0) {
    found.push(
      t(
        'catalogue.itemDetail.costs.uncostedOrders',
        { count: sums.uncosted_orders },
        sums.uncosted_orders,
      ),
    )
  }
  if (engineering.value.uncosted_minutes > 0) {
    found.push(
      t('catalogue.itemDetail.costs.uncostedEngineering', {
        hours: formatHours(engineering.value.uncosted_minutes),
      }),
    )
  }
  return found
})

function lotNote(lot: MadeItemLotCostResponse): string {
  if (lot.missing > 0 || lot.uncosted_orders > 0) return t('catalogue.itemDetail.costs.lotIncomplete')
  return lot.estimated ? t('catalogue.itemDetail.costs.estimated') : ''
}

function onRowClick(event: DataTableRowClickEvent): void {
  emit('open-lot', (event.data as MadeItemLotCostResponse).lot_id)
}
</script>

<template>
  <Panel :header="t('catalogue.itemDetail.cards.costs')">
    <div class="card-scroll-body">
      <div v-if="loading && !cost" class="loading-state">
        <i class="mdi mdi-loading mdi-spin" aria-hidden="true" />
      </div>
      <div v-else-if="error" class="error-state">
        <i class="mdi mdi-alert-outline" aria-hidden="true" />
        {{ t('catalogue.itemDetail.sectionError') }}
      </div>
      <template v-else-if="cost && finished && engineering">
        <SelectButton
          v-model="view"
          class="view"
          :options="views"
          option-value="value"
          option-label="label"
          :allow-empty="false"
          size="small"
          :aria-label="t('catalogue.itemDetail.costs.view')"
          data-testid="cost-view"
        />
        <ExpectedItemCosts
          v-if="view === 'expected'"
          :key="item.id"
          :item-id="item.id"
          :start-quantity="lastQuantity"
          :refresh-on="refreshOn"
        />
        <div v-else class="costs">
          <section class="summary">
            <dl class="figures">
              <div>
                <dt>{{ t('catalogue.itemDetail.costs.perPiece') }}</dt>
                <dd data-testid="cost-per-piece">{{ formatPrice(finished.per_piece) }}</dd>
                <dd class="figure-hint">
                  {{
                    finished.lots > 0
                      ? t(
                          'catalogue.itemDetail.costs.basis',
                          { lots: finished.lots, pieces: formatQuantity(finished.good_pieces) },
                          finished.lots,
                        )
                      : t('catalogue.itemDetail.costs.noFinishedLot')
                  }}
                </dd>
              </div>
              <div>
                <dt>{{ t('catalogue.itemDetail.costs.engineering') }}</dt>
                <dd data-testid="cost-engineering">{{ formatPrice(engineeringAmount) }}</dd>
                <dd class="figure-hint">
                  {{ formatHours(engineering.minutes) }}
                  <template v-if="engineering.per_piece !== null && engineering.amount > 0">
                    {{
                      t('catalogue.itemDetail.costs.engineeringShare', {
                        amount: formatPrice(engineering.per_piece),
                      })
                    }}
                  </template>
                </dd>
              </div>
            </dl>

            <table v-if="finished.lots > 0" class="breakdown" data-testid="cost-breakdown">
              <thead>
                <tr>
                  <th scope="col">{{ t('catalogue.itemDetail.costs.kind') }}</th>
                  <th scope="col">{{ t('catalogue.itemDetail.costs.total') }}</th>
                  <th scope="col">{{ t('catalogue.itemDetail.costs.eachPiece') }}</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="row in breakdown" :key="row.kind">
                  <th scope="row">{{ t(`catalogue.itemDetail.costs.kinds.${row.kind}`) }}</th>
                  <td>{{ formatPrice(row.total) }}</td>
                  <td>{{ formatPrice(row.perPiece) }}</td>
                </tr>
              </tbody>
              <tfoot>
                <tr>
                  <th scope="row">{{ t('catalogue.itemDetail.costs.total') }}</th>
                  <td>{{ formatPrice(finished.total) }}</td>
                  <td>{{ formatPrice(finished.per_piece) }}</td>
                </tr>
              </tfoot>
            </table>
          </section>

          <section class="lots">
            <Message v-if="notes.length > 0" severity="warn" :closable="false" data-testid="cost-notes">
              <div v-for="note in notes" :key="note">{{ note }}</div>
            </Message>
            <p v-else-if="finished.estimated" class="figure-hint" data-testid="cost-estimated">
              {{ t('catalogue.itemDetail.costs.estimated') }}
            </p>

            <DataTable
              class="clickable-rows"
              :value="cost.lots"
              data-key="lot_id"
              size="small"
              :show-gridlines="isTableGridlinesEnabled"
              :striped-rows="isTableStripedEnabled"
              @row-click="onRowClick"
            >
              <template #empty>
                <EmptyState :message="t('catalogue.itemDetail.lots.empty')" />
              </template>
              <Column :header="t('catalogue.itemDetail.lots.columns.lotNumber')">
                <template #body="{ data }">
                  <span class="lot-number">{{ (data as MadeItemLotCostResponse).lot_number }}</span>
                </template>
              </Column>
              <Column :header="t('catalogue.itemDetail.lots.columns.status')">
                <template #body="{ data }">
                  <Tag
                    :value="t(`production.lots.status.${(data as MadeItemLotCostResponse).status}`)"
                    :severity="lotStatusSeverity[(data as MadeItemLotCostResponse).status]"
                  />
                </template>
              </Column>
              <Column :header="t('catalogue.itemDetail.costs.completed')">
                <template #body="{ data }">{{
                  formatDateOrDash((data as MadeItemLotCostResponse).completed_at)
                }}</template>
              </Column>
              <Column :header="t('catalogue.itemDetail.costs.goodPieces')" class="number">
                <template #body="{ data }">{{
                  formatQuantity((data as MadeItemLotCostResponse).good_pieces)
                }}</template>
              </Column>
              <Column
                v-for="kind in KINDS"
                :key="kind"
                :header="t(`catalogue.itemDetail.costs.kinds.${kind}`)"
                class="number"
              >
                <template #body="{ data }">{{
                  formatPrice(lotKindCost(data as MadeItemLotCostResponse, kind))
                }}</template>
              </Column>
              <Column :header="t('catalogue.itemDetail.costs.total')" class="number">
                <template #body="{ data }">
                  <i
                    v-if="lotNote(data as MadeItemLotCostResponse)"
                    v-tooltip.top="lotNote(data as MadeItemLotCostResponse)"
                    class="mdi mdi-information-outline"
                    role="img"
                    :aria-label="lotNote(data as MadeItemLotCostResponse)"
                  />
                  {{ formatPrice((data as MadeItemLotCostResponse).total) }}
                </template>
              </Column>
              <Column :header="t('catalogue.itemDetail.costs.eachPiece')" class="number">
                <template #body="{ data }">{{
                  formatPrice((data as MadeItemLotCostResponse).per_piece)
                }}</template>
              </Column>
            </DataTable>
          </section>
        </div>
      </template>
    </div>
  </Panel>
</template>

<style scoped lang="scss">
.loading-state {
  display: flex;
  justify-content: center;
  padding: var(--space-6);
  font-size: var(--font-size-2xl);
  color: var(--p-text-muted-color);
}

.error-state {
  padding: var(--space-5) 0;
  color: var(--p-text-muted-color);
  font-size: var(--font-size-sm);
  display: flex;
  align-items: center;
  gap: var(--space-2);
}

.view {
  margin-bottom: var(--space-4);
}

.costs {
  display: grid;
  grid-template-columns: minmax(18rem, 1fr) minmax(0, 2.5fr);
  align-items: start;
  gap: var(--space-5);

  @media (max-width: $bp-lg) {
    grid-template-columns: minmax(0, 1fr);
  }
}

.summary {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
  min-width: 0;
}

.figures {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-4) var(--space-6);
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

.figures .figure-hint,
.figure-hint {
  margin: 0;
  font-size: var(--font-size-sm);
  font-weight: 400;
  color: var(--p-text-muted-color);
}

.breakdown {
  width: 100%;
  border-collapse: collapse;
  font-size: var(--font-size-sm);

  th,
  td {
    padding: var(--space-1) var(--space-2);
    text-align: right;
    font-variant-numeric: tabular-nums;
  }

  th:first-child {
    padding-left: 0;
    text-align: left;
    font-weight: 400;
  }

  thead th {
    font-weight: 500;
    color: var(--p-text-muted-color);
  }

  tfoot :is(th, td) {
    border-top: 1px solid var(--p-content-border-color);
    font-weight: 600;
  }
}

.lots {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
  min-width: 0;
}

.lot-number {
  font-weight: 700;
}

:deep(.number) {
  text-align: right;
  font-variant-numeric: tabular-nums;

  .p-datatable-column-header-content {
    justify-content: flex-end;
  }
}
</style>
