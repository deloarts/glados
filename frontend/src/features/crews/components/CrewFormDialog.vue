<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import { Permission } from '@/core/auth/permissions'
import { getUserDirectory } from '@/core/api/users/getUserDirectory'
import { usePermissions } from '@/core/composables/usePermissions'
import { API_MAX_PAGE_SIZE } from '@/core/constants/table'
import { useCurrentUserStore } from '@/core/stores/currentUserStore'
import type { UserSummary } from '@/core/types/userResponse'
import { useFabricationMethodsStore } from '@/features/fabrication-methods'
import { useInspectionMethodsStore } from '@/features/inspection-methods'
import { useEntityFormDialog } from '@/shared/composables/useEntityFormDialog'
import { useMissingPermission } from '@/shared/composables/useMissingPermission'
import { labelName } from '@/shared/utils/localizeLabel'

import { getUserGroups } from '../api/people'
import { useCrewsStore } from '../stores/crewsStore'
import { canChangeMembers } from '../utils/crewRights'

import type { CrewMemberResponse, CrewResponse, UserGroupResponse } from '../types/crewTypes'

interface Props {
  crew?: CrewResponse | null
}

const props = defineProps<Props>()

const emit = defineEmits<{
  saved: [crew: CrewResponse]
}>()

const visible = defineModel<boolean>('visible', { default: false })

const { t } = useI18n()
const { hasPermission } = usePermissions()
const { missing } = useMissingPermission()
const currentUser = useCurrentUserStore()
const store = useCrewsStore()
const fabricationMethods = useFabricationMethodsStore()
const inspectionMethods = useInspectionMethodsStore()

type MemberRow = CrewMemberResponse

interface FormState {
  name: string
  note: string
  members: MemberRow[]
  fabrication_method_ids: number[]
  inspection_method_ids: number[]
}

// Members are active personal accounts: no service, shared or system user.
const people = ref<UserSummary[]>([])
const groups = ref<UserGroupResponse[]>([])

onMounted(async () => {
  if (fabricationMethods.items.length === 0) void fabricationMethods.refresh()
  if (inspectionMethods.items.length === 0) void inspectionMethods.refresh()
  const [directory, userGroups] = await Promise.all([
    getUserDirectory({ limit: API_MAX_PAGE_SIZE, is_active: true, is_service_account: false }),
    getUserGroups().catch(() => [] as UserGroupResponse[]),
  ])
  people.value = directory.items.filter((u) => !u.is_shared_account && !u.is_systemuser)
  groups.value = userGroups
})

const { form, submitting, errorMessage, isEditMode, onSubmit, onCancel } = useEntityFormDialog<
  CrewResponse,
  FormState
>({
  visible,
  entity: () => props.crew,
  emptyForm: () => ({
    name: '',
    note: '',
    members: [],
    fabrication_method_ids: [],
    inspection_method_ids: [],
  }),
  formFromEntity: (crew) => ({
    name: crew.name,
    note: crew.note ?? '',
    members: crew.members.map((m) => ({ ...m })),
    fabrication_method_ids: [...crew.fabrication_method_ids],
    inspection_method_ids: [...crew.inspection_method_ids],
  }),
  validate: (form) => (form.name.trim() ? null : t('crews.crews.form.errors.required')),
  save: (form, isEditMode, crew) => {
    const payload = {
      name: form.name.trim(),
      note: form.note.trim() || null,
      members: form.members.map((m) => ({ user_id: m.user_id, is_lead: m.is_lead })),
      fabrication_method_ids: form.fabrication_method_ids,
      inspection_method_ids: form.inspection_method_ids,
    }
    return isEditMode && crew ? store.update(crew.id, payload) : store.create(payload)
  },
  onSaved: (saved) => emit('saved', saved),
  unknownErrorMessage: t('crews.crews.form.errors.unknown'),
})

// write:crews changes the whole crew; a lead with write:crew_capacity only
// the members who are not leads.
const canManage = computed(() => hasPermission(Permission.WRITE_CREWS))
const canEditMembers = computed(() =>
  props.crew ? canChangeMembers(hasPermission, props.crew, currentUser.user?.id) : canManage.value,
)
const manageBlocked = computed(() => missing(Permission.WRITE_CREWS))

const addableOptions = computed(() =>
  people.value.filter((u) => !form.members.some((m) => m.user_id === u.id)),
)

function addMember(userId: number | null): void {
  const user = people.value.find((u) => u.id === userId)
  if (!user || form.members.some((m) => m.user_id === user.id)) return
  form.members.push({ user_id: user.id, full_name: user.full_name, is_lead: false, is_active: true })
}

function removeMember(member: MemberRow): void {
  form.members = form.members.filter((m) => m.user_id !== member.user_id)
}

function mayRemove(member: MemberRow): boolean {
  return canManage.value || (canEditMembers.value && !member.is_lead)
}

/** Copies a group's personal members once; the crew does not follow the group. */
function addFromGroup(groupId: number | null): void {
  const group = groups.value.find((g) => g.id === groupId)
  for (const userId of group?.member_ids ?? []) addMember(userId)
}

const newMember = ref<number | null>(null)
const fromGroup = ref<number | null>(null)

function onAddMember(): void {
  addMember(newMember.value)
  newMember.value = null
}

function onAddFromGroup(): void {
  addFromGroup(fromGroup.value)
  fromGroup.value = null
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    :header="isEditMode ? t('crews.crews.form.editTitle') : t('crews.crews.form.createTitle')"
    :style="{ width: 'var(--dialog-width-md)' }"
  >
    <form class="crew-form" @submit.prevent="onSubmit">
      <div class="form-fields">
        <div class="field field-wide" v-tooltip="manageBlocked || undefined">
          <label for="crew-name">{{ t('crews.crews.form.fields.name') }} *</label>
          <InputText
            id="crew-name"
            v-model="form.name"
            :disabled="!canManage"
            fluid
            autocomplete="off"
          />
        </div>

        <div class="field field-wide">
          <span id="crew-members-label" class="field-label">{{
            t('crews.crews.form.fields.members')
          }}</span>
          <small class="hint">
            {{ canManage ? t('crews.crews.form.hints.members') : t('crews.crews.form.hints.leadOnly') }}
          </small>
          <ul class="member-list" aria-labelledby="crew-members-label" data-testid="crew-members">
            <li v-for="member in form.members" :key="member.user_id" class="member-row">
              <span class="member-name">
                {{ member.full_name }}
                <template v-if="!member.is_active">
                  <Tag :value="t('crews.crews.form.deactivated')" severity="secondary" />
                  <small class="hint">{{ t('crews.crews.form.hints.deactivated') }}</small>
                </template>
              </span>
              <span class="member-lead" v-tooltip="manageBlocked || undefined">
                <Checkbox
                  v-model="member.is_lead"
                  binary
                  :input-id="`crew-lead-${member.user_id}`"
                  :disabled="!canManage"
                />
                <label :for="`crew-lead-${member.user_id}`">{{
                  t('crews.crews.form.fields.lead')
                }}</label>
              </span>
              <Button
                icon="mdi mdi-close"
                size="small"
                severity="secondary"
                text
                :disabled="!mayRemove(member)"
                :aria-label="t('crews.crews.form.removeMember', { name: member.full_name })"
                v-tooltip.top.focus="t('crews.crews.form.removeMember', { name: member.full_name })"
                @click="removeMember(member)"
              />
            </li>
          </ul>
          <Select
            v-model="newMember"
            :options="addableOptions"
            option-label="full_name"
            option-value="id"
            filter
            fluid
            :disabled="!canEditMembers"
            :placeholder="t('crews.crews.form.fields.membersPlaceholder')"
            :aria-label="t('crews.crews.form.fields.membersPlaceholder')"
            @change="onAddMember"
          />
        </div>

        <div v-if="groups.length > 0" class="field field-wide">
          <label for="crew-add-from">{{ t('crews.crews.form.fields.addFrom') }}</label>
          <Select
            input-id="crew-add-from"
            v-model="fromGroup"
            :options="groups"
            option-label="name"
            option-value="id"
            filter
            fluid
            :disabled="!canEditMembers"
            :placeholder="t('crews.crews.form.fields.addFromPlaceholder')"
            :aria-label="t('crews.crews.form.fields.addFrom')"
            @change="onAddFromGroup"
          />
          <small class="hint">{{ t('crews.crews.form.hints.addFrom') }}</small>
        </div>

        <div class="field field-wide" v-tooltip="manageBlocked || undefined">
          <span id="crew-fabrication-label" class="field-label">{{
            t('crews.crews.form.fields.fabricationMethods')
          }}</span>
          <MultiSelect
            aria-labelledby="crew-fabrication-label"
            v-model="form.fabrication_method_ids"
            :options="fabricationMethods.items"
            :option-label="labelName"
            option-value="id"
            display="chip"
            filter
            fluid
            :disabled="!canManage"
            :placeholder="t('crews.crews.form.fields.methodsPlaceholder')"
          />
        </div>

        <div class="field field-wide" v-tooltip="manageBlocked || undefined">
          <span id="crew-inspection-label" class="field-label">{{
            t('crews.crews.form.fields.inspectionMethods')
          }}</span>
          <MultiSelect
            aria-labelledby="crew-inspection-label"
            v-model="form.inspection_method_ids"
            :options="inspectionMethods.items"
            :option-label="labelName"
            option-value="id"
            display="chip"
            filter
            fluid
            :disabled="!canManage"
            :placeholder="t('crews.crews.form.fields.methodsPlaceholder')"
          />
        </div>

        <div class="field field-wide" v-tooltip="manageBlocked || undefined">
          <label for="crew-note">{{ t('crews.crews.form.fields.note') }}</label>
          <Textarea
            id="crew-note"
            v-model="form.note"
            rows="3"
            fluid
            auto-resize
            :disabled="!canManage"
          />
        </div>
      </div>

      <Message v-if="errorMessage" severity="error" class="mt-2">{{ errorMessage }}</Message>

      <div class="form-footer">
        <Button
          type="button"
          :label="t('common.cancel')"
          severity="secondary"
          @click="onCancel"
          :disabled="submitting"
        />
        <Button
          type="submit"
          :label="t('common.save')"
          :loading="submitting"
          :disabled="!canEditMembers"
        />
      </div>
    </form>
  </Dialog>
</template>

<style scoped lang="scss">
.crew-form {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.form-fields {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: var(--space-3) var(--space-4);
}

.field {
  display: flex;
  flex-direction: column;
  gap: var(--space-1);

  label,
  .field-label {
    font-size: var(--font-size-sm);
    font-weight: 500;
  }
}

.field-wide {
  grid-column: 1 / -1;
}

.hint {
  color: var(--p-text-muted-color);
}

.member-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: var(--space-1);
}

.member-row {
  display: flex;
  align-items: center;
  gap: var(--space-3);
}

.member-name {
  flex: 1;
}

.member-lead {
  display: inline-flex;
  align-items: center;
  gap: var(--space-1);

  label {
    font-weight: normal;
  }
}
</style>
