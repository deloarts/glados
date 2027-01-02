import { computed } from 'vue'

import { Permission } from '@/core/auth/permissions'
import { usePermissions } from './usePermissions'

/**
 * Whether the user may see and change costs. Every price, offer, extra cost
 * and sum is left out of the page without read:costs, and every price field
 * without both permissions: the backend withholds the values, so a dash in
 * their place would read as a price nobody entered.
 */
export function useCostAccess() {
  const { hasPermission } = usePermissions()
  const canReadCosts = computed(() => hasPermission(Permission.READ_COSTS))
  const canWriteCosts = computed(() => canReadCosts.value && hasPermission(Permission.WRITE_COSTS))
  return { canReadCosts, canWriteCosts }
}
