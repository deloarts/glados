import { Permission } from '@/core/auth/permissions'
import { usePermissions } from '@/core/composables/usePermissions'
import { useCurrentUserStore } from '@/core/stores/currentUserStore'

/**
 * Who may edit a project or a product: whoever holds manage:projects, and
 * the record's designated user without any further permission. The backend
 * applies the same rule to the record, its contacts, files and devices.
 */
export function useDesignatedEditRights(): {
  canEdit: (record: { designated_user_id: number | null } | null | undefined) => boolean
} {
  const { hasPermission } = usePermissions()
  const currentUserStore = useCurrentUserStore()

  return {
    canEdit: (record) => {
      if (!record) return false
      if (hasPermission(Permission.MANAGE_PROJECTS)) return true
      const userId = currentUserStore.user?.id
      return userId !== undefined && record.designated_user_id === userId
    },
  }
}
