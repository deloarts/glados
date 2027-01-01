<script setup lang="ts">
/**
 * Stands in for a lazy tab whose file did not arrive. The browser remembers a
 * failed import, so only loading the page again asks for the file once more.
 */
import { useI18n } from 'vue-i18n'

import EmptyState from '@/shared/components/EmptyState.vue'

const { t } = useI18n()

const reload = () => window.location.reload()
</script>

<template>
  <EmptyState icon="mdi mdi-alert-circle-outline" :message="t('common.pageNotLoaded')">
    <Button
      :label="t('common.reload')"
      icon="mdi mdi-refresh"
      size="small"
      severity="secondary"
      @click="reload"
    />
  </EmptyState>
</template>
