<script setup lang="ts">
// The promises an Auto-Plan draft would change, per lot and per project: the
// status and forecast finish now against the ones the draft gives. A status
// that changes is marked as turning; a later or earlier finish alone is not.
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import { formatISODate } from '@/core/utils/dates'
import { getEmptyPlaceholder } from '@/core/utils/emptyValue'
import { promiseStatusIcon, promiseStatusSeverity } from '@/shared/promise'

import type { PromiseStatus } from '@/shared/promise'
import type { PromiseChangeResponse } from '../types/scheduleBoardResponse'

const props = defineProps<{
  lots: PromiseChangeResponse[]
  projects: PromiseChangeResponse[]
}>()

const { t } = useI18n()

const groups = computed(() => [
  { key: 'lots', rows: props.lots },
  { key: 'projects', rows: props.projects },
])

function day(value: string | null | undefined): string {
  return value ? formatISODate(value) : getEmptyPlaceholder()
}

function statusLabel(status: PromiseStatus): string {
  return t(`production.promise.status.${status}`)
}
</script>

<template>
  <section class="autoplan-promises" data-testid="autoplan-promise-changes">
    <h3 class="autoplan-promises-title">{{ t('productionSchedule.autoPlan.review.promises.title') }}</h3>
    <p v-if="lots.length === 0 && projects.length === 0" class="autoplan-promises-none">
      {{ t('productionSchedule.autoPlan.review.promises.none') }}
    </p>
    <template v-for="group in groups" :key="group.key">
      <DataTable
        v-if="group.rows.length > 0"
        :value="group.rows"
        size="small"
        data-key="id"
        :data-testid="`autoplan-promise-${group.key}`"
      >
        <Column :header="t(`productionSchedule.autoPlan.review.promises.${group.key}`)">
          <template #body="{ data }">
            <span class="promise-number">{{ data.number }}</span>
            <Tag
              v-if="data.turns"
              class="promise-turns"
              severity="warn"
              :value="t('productionSchedule.autoPlan.review.promises.turns')"
            />
          </template>
        </Column>
        <Column :header="t('productionSchedule.autoPlan.review.promises.target')">
          <template #body="{ data }">{{ day(data.target_date) }}</template>
        </Column>
        <Column :header="t('productionSchedule.autoPlan.review.promises.before')">
          <template #body="{ data }">
            <div class="promise-cell">
              <Tag
                v-if="data.before_status"
                :value="statusLabel(data.before_status)"
                :severity="promiseStatusSeverity[data.before_status as PromiseStatus]"
                :icon="promiseStatusIcon[data.before_status as PromiseStatus]"
              />
              <span>{{ day(data.before_finish) }}</span>
            </div>
          </template>
        </Column>
        <Column :header="t('productionSchedule.autoPlan.review.promises.after')">
          <template #body="{ data }">
            <div class="promise-cell">
              <Tag
                :value="statusLabel(data.after_status)"
                :severity="promiseStatusSeverity[data.after_status as PromiseStatus]"
                :icon="promiseStatusIcon[data.after_status as PromiseStatus]"
              />
              <span>{{ day(data.after_finish) }}</span>
            </div>
          </template>
        </Column>
      </DataTable>
    </template>
  </section>
</template>

<style scoped lang="scss">
.autoplan-promises {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
}

.autoplan-promises-title {
  margin: 0;
  font-size: var(--font-size-md);
  font-weight: 600;
}

.autoplan-promises-none {
  font-size: var(--font-size-sm);
  color: var(--p-text-muted-color);
}

.promise-number {
  font-weight: 500;
  margin-right: var(--space-2);
}

.promise-cell {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  font-size: var(--font-size-sm);
}
</style>
