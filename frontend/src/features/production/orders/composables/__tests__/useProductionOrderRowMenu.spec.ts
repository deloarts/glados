import { describe, it, expect, vi } from 'vitest'
import { defineComponent, h, ref } from 'vue'

import { createPinia, setActivePinia } from 'pinia'

import { Permission } from '@/core/auth/permissions'
import { useCurrentUserStore } from '@/core/stores/currentUserStore'
import { mountWithApp } from '@/test-utils/mountWithApp'
import { userWithPermissions } from '@/test-utils/factories'
import { makeProductionOrderResponse } from '@/test-utils/factories/productionOrder'
import { useProductionOrderRowMenu, type ProductionOrderRowActions } from '../useProductionOrderRowMenu'

import { makeLot, makePosition } from '../../../lots/__tests__/fixtures'

import type { MenuItem } from 'openvue/menuitem'
import type { LotStepResponse } from '../../../types/productionLotsResponse'
import type { ProductionOrderResponse } from '../../../types/productionOrdersResponse'

const inspectionStep = { id: 1, role: 'inspection', position_id: 7 } as unknown as LotStepResponse

function mountMenu(row: ProductionOrderRowActions | null, permissions?: string[]) {
  const open = {
    order: vi.fn<(order: ProductionOrderResponse) => void>(),
    lot: vi.fn<(order: ProductionOrderResponse) => void>(),
    item: vi.fn<(order: ProductionOrderResponse) => void>(),
  }
  const current = ref(row)
  let items: () => MenuItem[] = () => []
  const Host = defineComponent({
    setup() {
      const menu = useProductionOrderRowMenu({ actions: () => current.value, open })
      items = () => menu.items.value
      return () => h('div')
    },
  })
  const pinia = createPinia()
  setActivePinia(pinia)
  if (permissions) useCurrentUserStore().user = userWithPermissions(permissions)
  mountWithApp(Host, { pinia })
  return { items: () => items(), open }
}

function find(items: MenuItem[], label: string): MenuItem | undefined {
  return items.find((item) => item.label === label)
}

describe('useProductionOrderRowMenu', () => {
  it('offers nothing without a row', () => {
    expect(mountMenu(null).items()).toEqual([])
  })

  it('offers the card actions of a queued order and runs them on the row', () => {
    const order = makeProductionOrderResponse({ can_start: true, machine_id: 1 })
    const onStart = vi.fn<(order: ProductionOrderResponse) => void>()
    const { items, open } = mountMenu({ order, lot: null, canWrite: true, canManage: true, onStart })

    const labels = items().map((item) => item.label).filter(Boolean)
    expect(labels).toEqual(
      expect.arrayContaining(['Open Order', 'Open Lot', 'Open Item', 'Start', 'Pin to Top', 'Print Label']),
    )

    find(items(), 'Start')?.command?.({} as never)
    find(items(), 'Open Lot')?.command?.({} as never)
    expect(onStart).toHaveBeenCalledWith(order)
    expect(open.lot).toHaveBeenCalledWith(order)
  })

  it('disables the actions without the rights and names the reason', () => {
    const order = makeProductionOrderResponse({ can_start: true, machine_id: 1 })
    const { items } = mountMenu({ order, lot: null, canWrite: false, canManage: false })

    const start = find(items(), 'Start')
    expect(start?.disabled).toBe(true)
    expect(start?.title).toBeTruthy()
    expect(find(items(), 'Pin to Top')?.disabled).toBe(true)
  })

  it('keeps the steps a finished order cannot take, disabled', () => {
    const order = makeProductionOrderResponse({ status: 'completed' })
    const { items } = mountMenu({ order, lot: null, canWrite: true, canManage: true })

    expect(find(items(), 'Start')?.disabled).toBe(true)
    expect(find(items(), 'Pause')?.disabled).toBe(true)
    expect(find(items(), 'Complete')?.disabled).toBe(true)
    expect(find(items(), 'Print Docket')).toBeDefined()
  })

  it('names the reason on every step the status rules out', () => {
    const row = { lot: null, canWrite: true, canManage: true }
    const queued = mountMenu({ ...row, order: makeProductionOrderResponse({ status: 'queued' }) })
    expect(find(queued.items(), 'Pause')?.title).toBe('Only a running order can be paused.')
    expect(find(queued.items(), 'Complete')?.title).toBe('Only a running order can be completed.')

    const running = mountMenu({
      ...row,
      order: makeProductionOrderResponse({ status: 'in_progress' }),
    })
    expect(find(running.items(), 'Start')?.title).toBe('The order is already running.')

    const done = mountMenu({ ...row, order: makeProductionOrderResponse({ status: 'completed' }) })
    for (const label of ['Start', 'Pause', 'Complete']) {
      expect(find(done.items(), label)?.title).toBe('The order is finished.')
    }
  })

  it('opens with Open and Open in New Tab first', () => {
    const order = makeProductionOrderResponse()
    const { items } = mountMenu({ order, lot: null, canWrite: true, canManage: true })

    expect(items().slice(0, 2).map((item) => item.label)).toEqual(['Open Order', 'Open in New Tab'])
  })

  describe('scrap at an inspection', () => {
    const order = makeProductionOrderResponse({
      status: 'in_progress',
      lot_position_id: 7,
      actions: ['scrap'],
    })
    const lot = makeLot([
      makePosition({ id: 7, steps: [inspectionStep] }),
    ])

    function scrapItem(permissions: string[]) {
      const { items } = mountMenu({ order, lot, canWrite: true, canManage: true }, permissions)
      return find(items(), 'Scrap Pieces')
    }

    it('is disabled with its reason without the inspection permission', () => {
      const item = scrapItem([Permission.WRITE_PRODUCTION_ORDERS])
      expect(item?.disabled).toBe(true)
      expect(item?.title).toContain('QA decision')
    })

    it('is offered to an inspector', () => {
      const item = scrapItem([Permission.WRITE_PRODUCTION_ORDERS, Permission.WRITE_INSPECTIONS])
      expect(item?.disabled).toBe(false)
      expect(item?.title).toBeUndefined()
    })
  })
})
