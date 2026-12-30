<script setup lang="ts">
import { useI18n } from 'vue-i18n'

import { formatISODate } from '@/core/utils/dates'

import type { ImportCellIssue } from '../types/spreadsheetImport'

/**
 * What the review step says about the cells of one row that could not be read
 * without doubt: the text of the cell, how it was read, and the other reading
 * or an empty field to take instead.
 */
defineProps<{
  issues: ImportCellIssue[]
  fieldLabel: (issue: ImportCellIssue) => string
}>()

const emit = defineEmits<{ resolve: [issue: ImportCellIssue, value: string | number | null] }>()

const { t, locale } = useI18n()

function shown(value: string | number): string {
  if (typeof value === 'string') return formatISODate(value)
  return new Intl.NumberFormat(locale.value === 'deAT' ? 'de-AT' : 'en-GB', {
    maximumFractionDigits: 10,
  }).format(value)
}
</script>

<template>
  <div v-for="issue in issues" :key="issue.payloadKey" class="cell-issue" data-testid="import-cell-issue">
    <span :class="issue.issue">
      <template v-if="issue.issue === 'ambiguous'">
        {{
          t('spreadsheetImport.cells.ambiguous', {
            field: fieldLabel(issue),
            raw: issue.raw,
            value: shown(issue.value!),
          })
        }}
      </template>
      <template v-else>
        {{ t(`spreadsheetImport.cells.invalid.${issue.kind}`, { field: fieldLabel(issue), raw: issue.raw }) }}
        <template v-if="issue.required">{{ t('spreadsheetImport.cells.fixRequired') }}</template>
      </template>
    </span>
    <span class="choices">
      <Button
        v-if="issue.alternative !== undefined"
        :label="t('spreadsheetImport.cells.take', { value: shown(issue.alternative) })"
        size="small"
        severity="secondary"
        @click="emit('resolve', issue, issue.alternative)"
      />
      <Button
        v-if="issue.issue === 'ambiguous'"
        :label="t('spreadsheetImport.cells.keep', { value: shown(issue.value!) })"
        size="small"
        severity="secondary"
        text
        @click="emit('resolve', issue, issue.value)"
      />
      <Button
        v-else-if="!issue.required"
        :label="t('spreadsheetImport.cells.leaveEmpty')"
        size="small"
        severity="secondary"
        @click="emit('resolve', issue, null)"
      />
    </span>
  </div>
</template>

<style scoped lang="scss">
.cell-issue {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--space-1);
  font-size: var(--font-size-sm);
}

.ambiguous {
  color: var(--p-orange-500);
}

.invalid {
  color: var(--p-red-500);
}

.choices {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-1);
}
</style>
