<script setup lang="ts">
import { useI18n } from 'vue-i18n'

/**
 * Shows a settings tab only once its values are there. A tab fills its form
 * from them, so before that the form holds defaults, and saving those would
 * overwrite what is stored.
 */
defineProps<{
  loaded: boolean
  /** The last attempt failed. */
  failed: boolean
}>()

defineEmits<{ retry: [] }>()

const { t } = useI18n()
</script>

<template>
  <slot v-if="loaded" />
  <div v-else class="load-gate">
    <Message v-if="failed" severity="error" :closable="false">
      <div class="failure">
        <span>{{ t('adminSettings.loadFailed') }}</span>
        <Button
          :label="t('common.reload')"
          icon="mdi mdi-refresh"
          severity="secondary"
          size="small"
          @click="$emit('retry')"
        />
      </div>
    </Message>
    <ProgressSpinner v-else :aria-label="t('adminSettings.loading')" />
  </div>
</template>

<style scoped lang="scss">
.load-gate {
  display: flex;
  justify-content: center;
  padding: var(--space-4);
}

.failure {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-3);
}
</style>
