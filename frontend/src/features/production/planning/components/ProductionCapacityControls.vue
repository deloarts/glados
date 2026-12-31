<script setup lang="ts">
// The capacity tab looks at a date range; the planning actions sit on the
// planning board.
import { useI18n } from 'vue-i18n'

import ControlsBar from '@/shared/components/resource-view/ControlsBar.vue'
import { HelpButton } from '@/shared/help'

// Null once the user clears the range.
const dateRange = defineModel<[Date, Date] | null>('dateRange', { required: true })

const { t } = useI18n()
</script>

<template>
  <ControlsBar>
    <template #start>
      <DatePicker
        v-model="dateRange"
        selection-mode="range"
        show-button-bar
        :placeholder="t('productionSchedule.dateRange')"
      />
    </template>
    <template #handbook>
      <HelpButton rounded />
    </template>
  </ControlsBar>
</template>
