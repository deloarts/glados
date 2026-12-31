<script setup lang="ts">
/**
 * The contacts of a project on its overview: its product's, inherited,
 * which the project can mute for itself, and its own, which it can unlink.
 */
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import { ContactLinksSection } from '@/features/contacts'
import type { ContactLinksApi, LinkedContactRow } from '@/features/contacts'
import { LiveResource } from '@/core/realtime/resources'
import { useDesignatedEditRights } from '@/shared/composables/useDesignatedEditRights'
import type { LiveSignal } from '@/core/realtime/types'
import {
  getProjectContacts,
  linkProjectContact,
  setProjectContactMeetingNotes,
  unlinkProjectContact,
} from '../api/projectContactsApi'
import type { ProjectContactResponse } from '../api/projectContactsApi'
import type { ProjectResponse } from '../types/projectResponse'

const props = defineProps<{
  project: ProjectResponse
}>()

const { t } = useI18n()

// Linking follows the project's own edit rights: a project manager or its designated user.
const { canEdit } = useDesignatedEditRights()
const canWrite = computed(() => canEdit(props.project))
const writeBlocked = computed(() => (canWrite.value ? '' : t('resources.projects.detail.editDesignatedOnly')))

const api = computed<ContactLinksApi<ProjectContactResponse>>(() => {
  const id = props.project.id
  return {
    list: () => getProjectContacts(id),
    link: (contactId, receives) => linkProjectContact(id, contactId, receives),
    setMeetingNotes: (contactId, receives) => setProjectContactMeetingNotes(id, contactId, receives),
    unlink: (contactId) => unlinkProjectContact(id, contactId),
  }
})

const productNumber = computed(() => props.project.product?.product_number ?? null)

function toRow(entry: ProjectContactResponse): LinkedContactRow {
  return {
    contact: entry.contact,
    receivesMeetingNotes: entry.receives_meeting_notes,
    sourceLabel: entry.inherited
      ? productNumber.value
        ? t('contacts.links.fromProduct', { number: productNumber.value })
        : t('contacts.links.fromProductUnnamed')
      : null,
    sourceHint: entry.inherited ? t('contacts.links.inheritedHint') : null,
    canUnlink: !entry.inherited,
  }
}

// The project lists its product's links too, so a change there concerns it.
function concernsProject(signal: LiveSignal): boolean {
  if (signal.resource === LiveResource.PROJECT_CONTACTS) return signal.id === props.project.id
  if (signal.resource === LiveResource.PRODUCT_CONTACTS) return signal.id === props.project.product_id
  return true
}

const customerName = computed(
  () => props.project.customer?.name ?? props.project.product?.customer?.name ?? null,
)
</script>

<template>
  <ContactLinksSection
    :owner-key="`project-${project.id}-${project.product_id ?? 'none'}`"
    :hint="t('contacts.links.projectHint')"
    :api="api"
    :to-row="toRow"
    :customer-id="project.customer_id ?? project.product?.customer_id ?? null"
    :customer-name="customerName"
    show-source
    :can-write="canWrite"
    :write-blocked="writeBlocked"
    :live-resources="[LiveResource.PROJECT_CONTACTS, LiveResource.PRODUCT_CONTACTS, LiveResource.CONTACTS]"
    :live-filter="concernsProject"
  />
</template>
