<script setup lang="ts">
// The desired delivery date of a demand table row in the display format,
// with the host's empty placeholder when the demand has none.
import { formatDateOrDash } from '@/core/utils/dates'

defineProps<{
  value: string | null | undefined
}>()
</script>

<template>{{ formatDateOrDash(value) }}</template>
