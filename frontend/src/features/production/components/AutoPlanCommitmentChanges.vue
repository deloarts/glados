<script setup lang="ts">
// The committed orders an Auto-Plan draft touches: those it breaks, by
// moving them to another machine or pool or off their committed day, and
// those it only shifts within their day. Shown only when there are any.
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { storeToRefs } from 'pinia'

import { useLayoutStore } from '@/core/stores/layoutStore'

import { formatISODate, formatISODateTime } from '@/core/utils/dates'
import { getEmptyPlaceholder } from '@/core/utils/emptyValue'
import { useMadeItemLabel } from '@/features/made-items'

import type { CommitmentChangeResponse } from '../types/scheduleBoardResponse'

const props = defineProps<{
  broken: CommitmentChangeResponse[]
  shifted: CommitmentChangeResponse[]
}>()

const { t } = useI18n()
const { format: madeItemLabel } = useMadeItemLabel()
const { isTableGridlinesEnabled, isTableStripedEnabled } = storeToRefs(useLayoutStore())

const groups = computed(() =>
  [
    { key: 'broken', rows: props.broken },
    { key: 'shifted', rows: props.shifted },
  ].filter((group) => group.rows.length > 0),
)

function moment(value: string | null | undefined): string {
  return value ? formatISODateTime(value) : getEmptyPlaceholder()
}
</script>

<template>
  <section v-if="groups.length > 0" class="autoplan-commitments" data-testid="autoplan-commitment-changes">
    <template v-for="group in groups" :key="group.key">
      <h3 class="autoplan-commitments-title">
        {{ t(`productionSchedule.autoPlan.review.commitments.${group.key}`, { count: group.rows.length }) }}
      </h3>
      <Message v-if="group.key === 'broken'" severity="warn" :closable="false">
        {{ t('productionSchedule.autoPlan.review.commitments.brokenHint') }}
      </Message>
      <DataTable
        :value="group.rows"
        size="small"
        data-key="order_id"
        :show-gridlines="isTableGridlinesEnabled"
        :striped-rows="isTableStripedEnabled"
        class="sticky-header-table"
        :data-testid="`autoplan-commitments-${group.key}`"
      >
        <Column header="#" class="column-fit" body-class="row-number">
          <template #body="{ index }">{{ index + 1 }}</template>
        </Column>
        <Column class="column-fit" field="production_order_number" :header="t('productionSchedule.columns.order')" />
        <Column class="column-fit" field="lot_number" :header="t('productionSchedule.columns.lot')" />
        <Column class="column-fit" :header="t('productionSchedule.columns.item')">
          <template #body="{ data }: { data: CommitmentChangeResponse }">
            {{ madeItemLabel(data.made_item_part_number, data.made_item_revision) }}
          </template>
        </Column>
        <Column class="column-fit" :header="t('productionSchedule.autoPlan.review.commitments.committedDay')">
          <template #body="{ data }">{{ formatISODate((data as CommitmentChangeResponse).committed_day) }}</template>
        </Column>
        <Column class="column-fit" :header="t('productionSchedule.autoPlan.before')">
          <template #body="{ data }">{{ moment((data as CommitmentChangeResponse).before_planned_start) }}</template>
        </Column>
        <Column class="column-fit" :header="t('productionSchedule.autoPlan.after')">
          <template #body="{ data }">
            {{ moment((data as CommitmentChangeResponse).after_planned_start) }}
            <Tag
              v-if="(data as CommitmentChangeResponse).moved"
              class="commitment-moved"
              severity="warn"
              :value="t('productionSchedule.autoPlan.review.commitments.moved')"
            />
          </template>
        </Column>
        <Column />
      </DataTable>
    </template>
  </section>
</template>

<style scoped lang="scss">
.autoplan-commitments {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
}

.autoplan-commitments-title {
  margin: 0;
  font-size: var(--font-size-md);
  font-weight: 600;
}

.commitment-moved {
  margin-left: var(--space-2);
}
</style>
