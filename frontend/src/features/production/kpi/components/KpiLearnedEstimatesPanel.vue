<script setup lang="ts">
// How accurate each estimate source has been against the actual time of
// the completed orders, how often the planner's expected complexity matched
// the operator's, and the inspection minutes per inspection method. It reads
// every sample learning holds, whatever period the filters show, and stays
// hidden while learning is off.
import { computed, onMounted } from 'vue'
import { useI18n } from 'vue-i18n'

import { useInspectionMethodsStore, inspectionMethodLabel } from '@/features/inspection-methods'
import { useLocaleFormat } from '@/core/i18n/composables/useLocaleFormat'
import { formatDecimal } from '@/core/utils/numbers'
import { useKpiFormat } from '../composables/useKpiFormat'
import EmptyState from '@/shared/components/EmptyState.vue'
import SectionCard from '@/shared/components/resource-view/SectionCard.vue'
import { HelpButton } from '@/shared/help'

import type {
  InspectionMinutesResponse,
  LearningReportResponse,
  SourceAccuracyResponse,
} from '../../learning/types/learnedEstimates'

const props = defineProps<{
  report: LearningReportResponse | null
}>()

const { t } = useI18n()
const { formatPercent } = useKpiFormat()
const { formatNumber } = useLocaleFormat()
// A factor always shows two decimals.
const FACTOR_FORMAT: Intl.NumberFormatOptions = { minimumFractionDigits: 2, maximumFractionDigits: 2 }
const inspectionMethods = useInspectionMethodsStore()

onMounted(() => {
  if (inspectionMethods.items.length === 0) void inspectionMethods.refresh()
})

const shown = computed(() => !!props.report && props.report.mode !== 'off')
const sources = computed(() => (props.report?.sources ?? []).filter((s) => s.samples > 0))

const agreement = computed(() => {
  const pairs = props.report?.complexity ?? []
  const total = pairs.reduce((sum, p) => sum + p.count, 0)
  const agreeing = pairs.filter((p) => p.expected === p.assessed).reduce((sum, p) => sum + p.count, 0)
  return { pairs, total, share: total > 0 ? agreeing / total : null }
})

function methodName(id: number): string {
  const method = inspectionMethods.getById(id)
  return method ? inspectionMethodLabel(method) : `#${id}`
}

// Without a recorded setup time the row leaves the setup out.
function inspectionRow(row: InspectionMinutesResponse): string {
  const values = {
    method: methodName(row.inspection_method_id),
    perPiece: formatDecimal(row.median_minutes_per_piece),
    count: row.samples,
  }
  return row.median_setup_minutes === null
    ? t('productionKpi.learnedEstimates.inspection.rowWithoutSetup', values)
    : t('productionKpi.learnedEstimates.inspection.row', {
        ...values,
        setup: formatDecimal(row.median_setup_minutes),
      })
}

function factor(row: SourceAccuracyResponse): string {
  if (row.factor === null) return formatDecimal(null)
  return row.source === 'none'
    ? t('production.learning.perPiece', { minutes: formatDecimal(row.factor) })
    : `× ${formatNumber(row.factor, FACTOR_FORMAT)}`
}
</script>

<template>
  <SectionCard v-if="shown" :title="t('productionKpi.learnedEstimates.title')" flush fill>
    <template #title-end>
      <i
        class="mdi mdi-information-outline kpi-panel-info"
        aria-hidden="true"
        v-tooltip.top="t('productionKpi.definitions.learnedEstimates')"
      />
      <HelpButton slug="production/learned-estimates" size="small" rounded />
    </template>
    <EmptyState v-if="!report?.samples" :message="t('productionKpi.learnedEstimates.empty')" />
    <div v-else class="learned-panel">
      <span v-if="!sources.length" class="learned-muted learned-note" data-testid="no-fabrication">{{
        t('productionKpi.learnedEstimates.noFabrication')
      }}</span>
      <DataTable v-else :value="sources" size="small" data-key="source">
        <Column :header="t('productionKpi.learnedEstimates.columns.source')">
          <template #body="{ data }">{{
            t(`production.learning.sources.${(data as SourceAccuracyResponse).source}`)
          }}</template>
        </Column>
        <Column field="samples" :header="t('productionKpi.learnedEstimates.columns.samples')" />
        <Column :header="t('productionKpi.learnedEstimates.columns.factor')">
          <template #body="{ data }">{{ factor(data as SourceAccuracyResponse) }}</template>
        </Column>
        <Column :header="t('productionKpi.learnedEstimates.columns.medianRatio')">
          <template #body="{ data }">{{
            (data as SourceAccuracyResponse).source === 'none'
              ? formatDecimal(null)
              : formatPercent((data as SourceAccuracyResponse).median_ratio)
          }}</template>
        </Column>
        <Column :header="t('productionKpi.learnedEstimates.columns.spread')">
          <template #body="{ data }">{{
            formatPercent((data as SourceAccuracyResponse).spread)
          }}</template>
        </Column>
      </DataTable>

      <div class="learned-section">
        <span class="learned-heading">{{ t('productionKpi.learnedEstimates.complexity.title') }}</span>
        <span v-if="agreement.total === 0" class="learned-muted">{{
          t('productionKpi.learnedEstimates.complexity.empty')
        }}</span>
        <template v-else>
          <span class="learned-muted" data-testid="complexity-agreement">{{
            t('productionKpi.learnedEstimates.complexity.agreement', {
              share: formatPercent(agreement.share),
              count: agreement.total,
            })
          }}</span>
          <ul class="learned-list">
            <li v-for="pair in agreement.pairs" :key="`${pair.expected}-${pair.assessed}`">
              {{
                t('productionKpi.learnedEstimates.complexity.pair', {
                  expected: t(`productionAssessment.complexity.${pair.expected}`),
                  assessed: t(`productionAssessment.complexity.${pair.assessed}`),
                  count: pair.count,
                })
              }}
            </li>
          </ul>
        </template>
      </div>

      <div class="learned-section">
        <span class="learned-heading">{{ t('productionKpi.learnedEstimates.inspection.title') }}</span>
        <span v-if="!report.inspection.length" class="learned-muted">{{
          t('productionKpi.learnedEstimates.inspection.empty')
        }}</span>
        <ul v-else class="learned-list">
          <li v-for="row in report.inspection" :key="row.inspection_method_id">
            {{ inspectionRow(row) }}
          </li>
        </ul>
      </div>
    </div>
  </SectionCard>
</template>

<style scoped lang="scss">
.kpi-panel-info {
  color: var(--p-text-muted-color);
  cursor: help;
}

.learned-panel {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
  overflow: auto;
}

.learned-section {
  display: flex;
  flex-direction: column;
  gap: var(--space-1);
  padding: 0 var(--space-3) var(--space-2);
}

.learned-note {
  padding: var(--space-2) var(--space-3) 0;
}

.learned-heading {
  font-size: var(--font-size-sm);
  font-weight: 500;
}

.learned-muted {
  font-size: var(--font-size-sm);
  color: var(--p-text-muted-color);
}

.learned-list {
  margin: 0;
  padding-left: var(--space-4);
  font-size: var(--font-size-sm);
}
</style>
