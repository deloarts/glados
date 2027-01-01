<script setup lang="ts">
// One machine or pool in a picker for new work. An archived one keeps its tag
// and says why it is closed; the Select itself disables the option.
import { useI18n } from 'vue-i18n'

import ArchivedOptionTag from '@/shared/components/archivable/ArchivedOptionTag.vue'
import RefusableOption from '@/shared/components/archivable/RefusableOption.vue'

defineProps<{
  kind: 'machine' | 'pool'
  label: string
  archived: boolean
}>()

const { t } = useI18n()
</script>

<template>
  <RefusableOption :reason="archived ? t(`production.archivedTarget.${kind}`) : null">
    <span>{{ label }}</span>
    <ArchivedOptionTag v-if="archived" />
  </RefusableOption>
</template>
