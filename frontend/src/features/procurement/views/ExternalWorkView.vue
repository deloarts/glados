<script setup lang="ts">
import PageLayout from '@/shared/components/resource-view/PageLayout.vue'
import DeferredTable from '@/shared/components/resource-view/DeferredTable.vue'
import { useExternalWorkStore } from '../stores/externalWorkStore'
import ExternalWorkTable from '../components/ExternalWorkTable.vue'
import ExternalWorkViews from '../components/ExternalWorkViews.vue'

const externalWorkStore = useExternalWorkStore()
</script>

<template>
  <!-- A list without actions has no controls bar; its handbook button
       closes the views bar. -->
  <PageLayout>
    <template #views>
      <ExternalWorkViews />
    </template>
    <DeferredTable :loading="externalWorkStore.loading" :empty="externalWorkStore.items.length === 0">
      <ExternalWorkTable />
    </DeferredTable>
  </PageLayout>
</template>
