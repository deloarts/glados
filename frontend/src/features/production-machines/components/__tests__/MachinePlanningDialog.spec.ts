import { describe, it, expect, vi, afterEach } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { nextTick } from 'vue'

import { mountWithApp } from '@/test-utils/mountWithApp'
import { userWithPermissions } from '@/test-utils/factories'
import { useCurrentUserStore } from '@/core/stores/currentUserStore'
import { Permission } from '@/core/auth/permissions'
import type { ProductionMachineResponse } from '../../types/productionMachinesResponse'
import type {
  MachinePlanningRequest,
  MachinePlanningResponse,
} from '../../types/machinePlanningResponse'

const NO_HOURS = Object.fromEntries(Array.from({ length: 7 }, (_, d) => [String(d), []]))

const { getMock, setMock } = vi.hoisted(() => ({
  getMock: vi.fn<(id: number) => Promise<MachinePlanningResponse>>(),
  setMock: vi.fn<(id: number, body: MachinePlanningRequest) => Promise<MachinePlanningResponse>>(),
}))
vi.mock('../../api/getMachinePlanning', () => ({ getMachinePlanning: getMock }))
vi.mock('../../api/setMachinePlanning', () => ({ setMachinePlanning: setMock }))

import MachinePlanningDialog from '../MachinePlanningDialog.vue'

function planning(): MachinePlanningResponse {
  return {
    machine_id: 1,
    tending_load: 50,
    default_unattended_share: 20,
    plannable_share: 90,
    unattended_weekly_hours: NO_HOURS,
    changed: null,
  } as MachinePlanningResponse
}

async function mountDialog(permissions: string[]) {
  getMock.mockResolvedValue(planning())
  setMock.mockResolvedValue(planning())
  const pinia = createPinia()
  setActivePinia(pinia)
  useCurrentUserStore().user = userWithPermissions(permissions)
  const wrapper = mountWithApp(MachinePlanningDialog, {
    pinia,
    attachTo: document.body,
    props: { machine: { id: 1, internal_name: 'MILL-1' } as ProductionMachineResponse, visible: false },
  })
  await wrapper.setProps({ visible: true })
  await nextTick()
  await flushPromises()
  return wrapper
}

function saveButton(): HTMLButtonElement | null {
  return document.body.querySelector<HTMLButtonElement>('[data-testid="machine-planning-save"]')
}

afterEach(() => {
  document.body.innerHTML = ''
  vi.clearAllMocks()
})

describe('MachinePlanningDialog', () => {
  it('loads the machine planning and saves it back whole', async () => {
    const wrapper = await mountDialog([Permission.WRITE_MACHINES])

    expect(getMock).toHaveBeenCalledWith(1)
    saveButton()?.click()
    await flushPromises()

    expect(setMock).toHaveBeenCalledWith(1, {
      tending_load: 50,
      default_unattended_share: 20,
      plannable_share: 90,
      unattended_weekly_hours: NO_HOURS,
    })
    wrapper.unmount()
  })

  it('keeps saving disabled without write:machines', async () => {
    const wrapper = await mountDialog([])

    expect(saveButton()?.disabled).toBe(true)
    wrapper.unmount()
  })

  it('ignores the answer of a machine that is no longer open', async () => {
    const wrapper = await mountDialog([Permission.WRITE_MACHINES])
    await wrapper.setProps({ visible: false })
    let answerFirst: (value: MachinePlanningResponse) => void = () => {}
    getMock.mockReturnValueOnce(new Promise((resolve) => (answerFirst = resolve)))
    await wrapper.setProps({ visible: true })
    await wrapper.setProps({ visible: false })
    getMock.mockResolvedValueOnce({ ...planning(), machine_id: 2, tending_load: 70 })
    await wrapper.setProps({ machine: { id: 2, internal_name: 'MILL-2' } as ProductionMachineResponse, visible: true })
    await flushPromises()
    answerFirst({ ...planning(), tending_load: 10 })
    await flushPromises()

    saveButton()?.click()
    await flushPromises()

    expect(setMock).toHaveBeenCalledWith(2, expect.objectContaining({ tending_load: 70 }))
    wrapper.unmount()
  })

  it('closes when the planning cannot be loaded', async () => {
    const wrapper = await mountDialog([Permission.WRITE_MACHINES])
    await wrapper.setProps({ visible: false })
    getMock.mockRejectedValueOnce(new Error('offline'))
    await wrapper.setProps({ visible: true })
    await flushPromises()

    expect(wrapper.emitted('update:visible')?.at(-1)).toEqual([false])
    expect(setMock).not.toHaveBeenCalled()
    wrapper.unmount()
  })
})
