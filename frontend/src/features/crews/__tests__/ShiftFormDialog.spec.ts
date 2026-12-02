import { describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

import { mountWithApp } from '@/test-utils/mountWithApp'

import type { ShiftResponse, ShiftSaveRequest } from '../types/crewTypes'

const createShiftMock = vi.fn<(payload: ShiftSaveRequest) => Promise<ShiftResponse>>()

vi.mock('../api/shifts', () => ({
  getShifts: async () => ({ items: [], total: 0, limit: 25, skip: 0 }),
  createShift: (payload: ShiftSaveRequest) => createShiftMock(payload),
  updateShift: vi.fn<() => Promise<unknown>>(),
  archiveShift: vi.fn<() => Promise<unknown>>(),
  restoreShift: vi.fn<() => Promise<unknown>>(),
  placeShift: vi.fn<() => Promise<unknown>>(),
}))

import ShiftFormDialog from '../components/ShiftFormDialog.vue'
import { shift } from './fixtures'

describe('ShiftFormDialog', () => {
  it('creates a shift with the default week', async () => {
    const pinia = createPinia()
    setActivePinia(pinia)
    createShiftMock.mockResolvedValue(shift())
    const wrapper = mountWithApp(ShiftFormDialog, {
      pinia,
      attachTo: document.body,
      props: { visible: false, shift: null },
    })
    await wrapper.setProps({ visible: true })
    await flushPromises()

    const name = document.body.querySelector<HTMLInputElement>('#shift-name')
    if (!name) throw new Error('no name field')
    name.value = 'Early'
    name.dispatchEvent(new Event('input'))
    document.body.querySelector<HTMLFormElement>('form.shift-form')?.requestSubmit()
    await flushPromises()

    const [payload] = createShiftMock.mock.calls[0] ?? []
    expect(payload?.name).toBe('Early')
    expect(payload?.weekly_hours[0]).toEqual([{ start: '08:00', minutes: 480 }])
    expect(payload?.weekly_hours[6]).toEqual([])
    wrapper.unmount()
  })
})
