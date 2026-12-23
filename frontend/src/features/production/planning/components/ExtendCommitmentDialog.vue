<script setup lang="ts">
// Extends the floor's commitment in one click: commits the machine, place
// and day of every open order up to the end of the committed horizon. The
// table shows where each machine, pool and the manual work stands. The
// orders whose forecast left their committed day are listed, and "re-date"
// moves their committed day to the forecast one without moving anything.
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { useAppToast } from '@/core/composables/useAppToast'
import { watchLoadingBar } from '@/core/composables/useLoadingBar'
import { formatISODate } from '@/core/utils/dates'
import { getEmptyPlaceholder } from '@/core/utils/emptyValue'
import { extractApiError } from '@/core/utils/errors'
import EmptyState from '@/shared/components/EmptyState.vue'
import { HelpButton } from '@/shared/help'
import { extendCommitment } from '../../api/extendCommitment'
import { getCommitmentOverview } from '../../api/getCommitmentOverview'

import type {
  CommitmentOverviewResponse,
  CommitmentShiftResponse,
  ResourceCommitmentResponse,
} from '../../types/scheduleBoardResponse'

const visible = defineModel<boolean>('visible', { default: false })

const emit = defineEmits<{
  extended: []
}>()

const { t } = useI18n()
const toast = useAppToast()

const overview = ref<CommitmentOverviewResponse | null>(null)
const loading = ref(false)
watchLoadingBar(loading)
const extending = ref(false)
const redate = ref(false)
const errorMessage = ref<string | null>(null)

// A machine, a pool or the manual work, keyed by both ids.
const rows = computed(() =>
  (overview.value?.resources ?? []).map((row) => ({
    ...row,
    key: `${row.machine_id ?? ''}-${row.machine_pool_id ?? ''}`,
  })),
)

const newOrders = computed(() =>
  (overview.value?.resources ?? []).reduce((sum, row) => sum + row.new_orders, 0),
)

function resourceName(row: ResourceCommitmentResponse): string {
  if (row.machine_id == null && row.machine_pool_id == null) {
    return t('productionSchedule.commitment.manualWork')
  }
  return row.name || getEmptyPlaceholder()
}

function day(value: string | null | undefined): string {
  return value ? formatISODate(value) : getEmptyPlaceholder()
}

async function load(): Promise<void> {
  loading.value = true
  try {
    overview.value = await getCommitmentOverview()
  } catch (e) {
    errorMessage.value = extractApiError(e) ?? t('productionSchedule.commitment.loadFailed')
  } finally {
    loading.value = false
  }
}

watch(
  visible,
  (isVisible) => {
    if (!isVisible) return
    overview.value = null
    redate.value = false
    errorMessage.value = null
    void load()
  },
  { immediate: true },
)

async function onExtend(): Promise<void> {
  extending.value = true
  errorMessage.value = null
  try {
    const result = await extendCommitment({ redate: redate.value })
    toast.success(
      t('productionSchedule.commitment.title'),
      t('productionSchedule.commitment.extended', {
        date: formatISODate(result.committed_through),
        committed: result.committed,
        redated: result.redated,
      }),
    )
    emit('extended')
    visible.value = false
  } catch (e) {
    errorMessage.value = extractApiError(e) ?? t('productionSchedule.commitment.extendFailed')
  } finally {
    extending.value = false
  }
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    :style="{ width: 'var(--dialog-width-lg)' }"
  >
    <template #header>
      <div class="commitment-header">
        <span class="p-dialog-title">{{ t('productionSchedule.commitment.title') }}</span>
        <span class="commitment-help">
          <HelpButton slug="production/planning" anchor="extend" icon="mdi mdi-help" rounded />
        </span>
      </div>
    </template>
    <div v-if="overview" class="commitment-body" data-testid="commitment-overview">
      <p class="commitment-intro">
        {{
          t('productionSchedule.commitment.intro', {
            date: formatISODate(overview.committed_through),
            days: overview.horizon_working_days,
          })
        }}
      </p>

      <DataTable :value="rows" size="small" data-key="key">
        <Column :header="t('productionSchedule.commitment.columns.resource')">
          <template #body="{ data }">
            <span class="resource-name">
              <i
                v-if="(data as ResourceCommitmentResponse).machine_pool_id != null"
                class="mdi mdi-view-grid-outline"
                aria-hidden="true"
              />
              {{ resourceName(data as ResourceCommitmentResponse) }}
            </span>
          </template>
        </Column>
        <Column :header="t('productionSchedule.commitment.columns.committedThrough')">
          <template #body="{ data }">{{ day((data as ResourceCommitmentResponse).committed_through) }}</template>
        </Column>
        <Column :header="t('productionSchedule.commitment.columns.lastCommit')">
          <template #body="{ data }">{{ day((data as ResourceCommitmentResponse).last_commit) }}</template>
        </Column>
        <Column :header="t('productionSchedule.commitment.columns.status')">
          <template #body="{ data }">
            <Tag
              :severity="(data as ResourceCommitmentResponse).stale ? 'danger' : 'success'"
              :value="
                t(
                  (data as ResourceCommitmentResponse).stale
                    ? 'productionSchedule.commitment.stale'
                    : 'productionSchedule.commitment.current',
                )
              "
            />
          </template>
        </Column>
        <Column field="new_orders" :header="t('productionSchedule.commitment.columns.newOrders')" />
        <template #empty>
          <EmptyState :message="t('productionSchedule.commitment.empty')" />
        </template>
      </DataTable>

      <Message v-if="overview.shifted.length > 0" severity="warn" :closable="false">
        {{ t('productionSchedule.commitment.shifted', { count: overview.shifted.length }) }}
      </Message>
      <DataTable
        v-if="overview.shifted.length > 0"
        :value="overview.shifted"
        size="small"
        data-key="order_id"
        scrollable
        scroll-height="14rem"
        data-testid="commitment-shifted"
      >
        <Column field="production_order_number" :header="t('productionSchedule.columns.order')" />
        <Column field="lot_number" :header="t('productionSchedule.columns.lot')" />
        <Column :header="t('productionSchedule.autoPlan.review.commitments.committedDay')">
          <template #body="{ data }">{{ day((data as CommitmentShiftResponse).committed_day) }}</template>
        </Column>
        <Column :header="t('productionSchedule.commitment.columns.forecastDay')">
          <template #body="{ data }">{{ day((data as CommitmentShiftResponse).forecast_day) }}</template>
        </Column>
      </DataTable>
      <label v-if="overview.shifted.length > 0" class="redate-toggle">
        <Checkbox v-model="redate" binary data-testid="commitment-redate" />
        <span>
          {{ t('productionSchedule.commitment.redate') }}
          <small class="field-hint">{{ t('productionSchedule.commitment.redateHint') }}</small>
        </span>
      </label>
      <p v-else class="hint">
        {{
          t('productionSchedule.commitment.summary', {
            count: newOrders,
            resources: overview.resources.length,
          })
        }}
      </p>
    </div>

    <template #footer>
      <Message v-if="errorMessage" severity="error" class="footer-error" :closable="false">
        {{ errorMessage }}
      </Message>
      <Button
        :label="t('common.cancel')"
        severity="secondary"
        text
        :disabled="extending"
        @click="visible = false"
      />
      <Button
        :label="t('productionSchedule.commitment.extend')"
        icon="mdi mdi-calendar-check"
        :loading="extending"
        :disabled="!overview"
        data-testid="commitment-extend"
        @click="onExtend"
      />
    </template>
  </Dialog>
</template>

<style scoped lang="scss">
.commitment-header {
  display: flex;
  flex: 1 1 auto;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-4);
  min-width: 0;
}

.commitment-help :deep(.mdi) {
  font-size: var(--font-size-sm);
}

.commitment-body {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
}

.commitment-intro {
  margin: 0;
}

.resource-name {
  display: inline-flex;
  align-items: center;
  gap: var(--space-1);
  font-weight: 600;
}

.redate-toggle {
  display: flex;
  align-items: flex-start;
  gap: var(--space-2);
}

.redate-toggle .field-hint {
  display: block;
}

.footer-error {
  margin-right: auto;
}
</style>
