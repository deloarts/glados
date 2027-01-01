<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'

import EmptyState from '@/shared/components/EmptyState.vue'

/** Shown for an address no route matches, such as a mistyped or outdated link. */
const { t } = useI18n()
const route = useRoute()
</script>

<template>
  <EmptyState
    icon="mdi mdi-map-marker-question-outline"
    :message="t('common.notFound.message', { path: route.path })"
    data-testid="not-found"
  >
    <RouterLink to="/">{{ t('common.notFound.home') }}</RouterLink>
  </EmptyState>
</template>
