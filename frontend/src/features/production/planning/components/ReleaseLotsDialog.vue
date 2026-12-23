<script setup lang="ts">
// Lists the open lots not yet released to the floor with their material and
// forecast start, and releases the selected ones. A lot is ready when its
// material is in the house or dated on or before the last day of the
// committed horizon; a lot that is not ready can still be released.
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { useAppToast } from '@/core/composables/useAppToast'
import { watchLoadingBar } from '@/core/composables/useLoadingBar'
import { formatISODate } from '@/core/utils/dates'
import { getEmptyPlaceholder } from '@/core/utils/emptyValue'
import { extractApiError } from '@/core/utils/errors'
import EmptyState from '@/shared/components/EmptyState.vue'
import { HelpButton } from '@/shared/help'
import { getReleaseCandidates, releaseLots } from '../../api/releaseLots'

import type { ReleaseCandidateResponse } from '../../types/scheduleBoardResponse'

const visible = defineModel<boolean>('visible', { default: false })

const emit = defineEmits<{
  released: []
}>()

const { t } = useI18n()
const toast = useAppToast()

const candidates = ref<ReleaseCandidateResponse[] | null>(null)
const selected = ref<ReleaseCandidateResponse[]>([])
const loading = ref(false)
watchLoadingBar(loading)
const releasing = ref(false)
const errorMessage = ref<string | null>(null)

const notReady = computed(() => selected.value.filter((lot) => !lot.ready).length)

function day(value: string | null | undefined): string {
  return value ? formatISODate(value) : getEmptyPlaceholder()
}

function material(lot: ReleaseCandidateResponse): string {
  const kind = t(`productionSchedule.release.material.${lot.material}`)
  return lot.material === 'dated' ? `${kind} ${day(lot.material_day)}` : kind
}

async function load(): Promise<void> {
  loading.value = true
  try {
    candidates.value = await getReleaseCandidates()
  } catch (e) {
    errorMessage.value = extractApiError(e) ?? t('productionSchedule.release.loadFailed')
  } finally {
    loading.value = false
  }
}

watch(
  visible,
  (isVisible) => {
    if (!isVisible) return
    candidates.value = null
    selected.value = []
    errorMessage.value = null
    void load()
  },
  { immediate: true },
)

async function onRelease(): Promise<void> {
  releasing.value = true
  errorMessage.value = null
  try {
    const result = await releaseLots({ lot_ids: selected.value.map((lot) => lot.lot_id) })
    toast.success(
      t('productionSchedule.release.title'),
      t('productionSchedule.release.released', { released: result.released }),
    )
    emit('released')
    visible.value = false
  } catch (e) {
    errorMessage.value = extractApiError(e) ?? t('productionSchedule.release.releaseFailed')
  } finally {
    releasing.value = false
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
      <div class="release-header">
        <span class="p-dialog-title">{{ t('productionSchedule.release.title') }}</span>
        <span class="release-help">
          <HelpButton slug="production/lot-release" icon="mdi mdi-help" rounded />
        </span>
      </div>
    </template>
    <div class="release-body" data-testid="release-candidates">
      <p class="release-intro">{{ t('productionSchedule.release.intro') }}</p>

      <DataTable
        v-model:selection="selected"
        :value="candidates ?? []"
        :loading="loading"
        size="small"
        data-key="lot_id"
        scrollable
        scroll-height="24rem"
      >
        <Column selection-mode="multiple" header-style="width: 3rem" />
        <Column field="lot_number" :header="t('productionSchedule.columns.lot')" body-class="nowrap" />
        <Column field="project_number" :header="t('productionSchedule.columns.project')" />
        <Column :header="t('productionSchedule.columns.item')">
          <template #body="{ data }">
            {{ (data as ReleaseCandidateResponse).made_item_part_number }}
            <span class="item-name">{{ (data as ReleaseCandidateResponse).made_item_article_name }}</span>
          </template>
        </Column>
        <Column :header="t('productionSchedule.release.columns.material')" body-class="nowrap">
          <template #body="{ data }">{{ material(data as ReleaseCandidateResponse) }}</template>
        </Column>
        <Column
          :header="t('productionSchedule.release.columns.forecastStart')"
          header-class="nowrap"
          body-class="nowrap"
        >
          <template #body="{ data }">{{ day((data as ReleaseCandidateResponse).forecast_start) }}</template>
        </Column>
        <Column :header="t('productionSchedule.release.columns.ready')">
          <template #body="{ data }">
            <Tag
              :severity="(data as ReleaseCandidateResponse).ready ? 'success' : 'warn'"
              :value="
                t(
                  (data as ReleaseCandidateResponse).ready
                    ? 'productionSchedule.release.ready'
                    : 'productionSchedule.release.notReady',
                )
              "
            />
          </template>
        </Column>
        <template #empty>
          <EmptyState v-if="!loading" :message="t('productionSchedule.release.empty')" />
        </template>
      </DataTable>

      <Message v-if="notReady > 0" severity="warn" :closable="false">
        {{ t('productionSchedule.release.notReadyWarning', { count: notReady }) }}
      </Message>
    </div>

    <template #footer>
      <Message v-if="errorMessage" severity="error" class="footer-error" :closable="false">
        {{ errorMessage }}
      </Message>
      <Button
        :label="t('common.cancel')"
        severity="secondary"
        text
        :disabled="releasing"
        @click="visible = false"
      />
      <Button
        :label="t('productionSchedule.release.submit')"
        icon="mdi mdi-flag-checkered"
        :loading="releasing"
        :disabled="selected.length === 0"
        data-testid="release-submit"
        @click="onRelease"
      />
    </template>
  </Dialog>
</template>

<style scoped lang="scss">
.release-header {
  display: flex;
  flex: 1 1 auto;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-4);
  min-width: 0;
}

.release-help :deep(.mdi) {
  font-size: var(--font-size-sm);
}

.release-body {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
}

.release-intro {
  margin: 0;
}

:deep(.nowrap) {
  white-space: nowrap;
}

.item-name {
  margin-left: var(--space-1);
  color: var(--p-text-muted-color);
}

.footer-error {
  margin-right: auto;
}
</style>
