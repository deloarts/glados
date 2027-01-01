import { describe, it, expect, vi, afterEach } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { nextTick } from 'vue'
import ConfirmationService from 'openvue/confirmationservice'

import { mountWithApp } from '@/test-utils/mountWithApp'
import { userWithPermissions } from '@/test-utils/factories'
import { useCurrentUserStore } from '@/core/stores/currentUserStore'
import { Permission } from '@/core/auth/permissions'
import type { WeeklyHours } from '@/shared/utils/weeklyHours'
import type { ProductionMachineResponse } from '../../types/productionMachinesResponse'
import type { MachineCalendarExceptionResponse } from '../../types/machineCalendarResponse'

vi.mock('../../api/getMachineWorkingHours', () => ({
  getMachineWorkingHours: vi.fn<() => Promise<null>>().mockResolvedValue(null),
}))
vi.mock('../../api/getMachineCalendarExceptions', () => ({
  getMachineCalendarExceptions: vi
    .fn<() => Promise<MachineCalendarExceptionResponse[]>>()
    .mockResolvedValue([
      {
        id: 7,
        machine_id: 1,
        exception_date: '2026-12-24',
        available_minutes: 0,
        note: 'Christmas Eve',
      } as MachineCalendarExceptionResponse,
    ]),
}))
const companyWeek: WeeklyHours = {
  ...Object.fromEntries([0, 1, 2, 3, 4, 5, 6].map((day) => [day, []])),
  0: [{ start: '06:00', minutes: 300 }],
}
const getDefaultWorkingHoursMock = vi
  .fn<() => Promise<WeeklyHours>>()
  .mockImplementation(async () => companyWeek)
vi.mock('../../api/defaultWorkingHours', () => ({
  getDefaultWorkingHours: () => getDefaultWorkingHoursMock(),
}))

import MachineCalendarDialog from '../MachineCalendarDialog.vue'

async function mountDialog(permissions: string[]) {
  const pinia = createPinia()
  setActivePinia(pinia)
  useCurrentUserStore().user = userWithPermissions(permissions)
  const wrapper = mountWithApp(MachineCalendarDialog, {
    pinia,
    attachTo: document.body,
    props: { machine: { id: 1 } as ProductionMachineResponse, visible: false },
    global: { plugins: [ConfirmationService] },
  })
  await wrapper.setProps({ visible: true })
  await nextTick()
  await flushPromises()
  return wrapper
}

function tooltipOf(element: Element | null | undefined): string | undefined {
  return (element as (HTMLElement & { $_ptooltipValue?: string }) | null | undefined)?.$_ptooltipValue
}

afterEach(() => {
  document.body.innerHTML = ''
})

describe('MachineCalendarDialog', () => {
  it('lets a holder of write:machines edit, delete and add exceptions', async () => {
    const wrapper = await mountDialog([Permission.WRITE_MACHINES])

    const submit = document.body.querySelector<HTMLButtonElement>(
      '[data-testid="machine-calendar-exception-submit"]',
    )
    expect(submit?.disabled).toBe(false)
    const remove = document.body.querySelector<HTMLButtonElement>('.row-actions button[aria-label="Delete"]')
    expect(remove?.disabled).toBe(false)
    wrapper.unmount()
  })

  it('shows the exception controls disabled with the missing permission without write:machines', async () => {
    const wrapper = await mountDialog([])

    const submit = document.body.querySelector<HTMLButtonElement>(
      '[data-testid="machine-calendar-exception-submit"]',
    )
    expect(submit?.disabled).toBe(true)
    expect(tooltipOf(submit?.parentElement)).toBe('This needs the permission Write Production Machines.')

    const rowActions = document.body.querySelector('.row-actions')
    expect(rowActions?.querySelectorAll('button:disabled')).toHaveLength(2)
    expect(tooltipOf(rowActions)).toBe('This needs the permission Write Production Machines.')
    wrapper.unmount()
  })

  it('reads the default hours from the calendar route', async () => {
    const wrapper = await mountDialog([Permission.WRITE_MACHINES])
    expect(wrapper.findComponent({ name: 'WeeklyHoursGrid' }).props('hours')).toEqual(companyWeek)
    wrapper.unmount()
  })

  it('closes when the hours of the machine cannot be loaded', async () => {
    const { getMachineWorkingHours } = await import('../../api/getMachineWorkingHours')
    vi.mocked(getMachineWorkingHours).mockRejectedValueOnce(new Error('offline'))
    const wrapper = await mountDialog([Permission.WRITE_MACHINES])

    expect(wrapper.emitted('update:visible')).toEqual([[false]])
    wrapper.unmount()
  })

  it('offers no hours to save when the default cannot be read', async () => {
    getDefaultWorkingHoursMock.mockRejectedValueOnce(new Error('offline'))
    const wrapper = await mountDialog([Permission.WRITE_MACHINES])

    expect(document.body.textContent).toContain("The company's working hours could not be loaded.")
    expect(wrapper.findComponent({ name: 'WeeklyHoursGrid' }).exists()).toBe(false)
    expect(wrapper.findComponent({ name: 'SelectButton' }).props('disabled')).toBe(true)
    wrapper.unmount()
  })

  it('ignores the answer of a machine that is no longer open', async () => {
    let answerFirst: (week: WeeklyHours) => void = () => {}
    getDefaultWorkingHoursMock.mockReturnValueOnce(new Promise((resolve) => (answerFirst = resolve)))
    const wrapper = await mountDialog([Permission.WRITE_MACHINES])
    await wrapper.setProps({ visible: false })
    await wrapper.setProps({ machine: { id: 2 } as ProductionMachineResponse, visible: true })
    await flushPromises()

    answerFirst(Object.fromEntries([0, 1, 2, 3, 4, 5, 6].map((day) => [day, []])))
    await flushPromises()

    expect(wrapper.findComponent({ name: 'WeeklyHoursGrid' }).props('hours')).toEqual(companyWeek)
    wrapper.unmount()
  })
})
