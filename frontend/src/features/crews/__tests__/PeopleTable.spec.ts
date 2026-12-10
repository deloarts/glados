import { describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'

import { mountWithApp } from '@/test-utils/mountWithApp'

const getShiftExceptionsMock = vi.hoisted(() => vi.fn<() => Promise<unknown[]>>())

vi.mock('../api/people', async () => {
  const { person } = await import('./fixtures')
  return {
    getPeople: async () => [person()],
    updatePerson: vi.fn<() => Promise<unknown>>(),
    getAbsences: async () => [],
    saveAbsence: vi.fn<() => Promise<unknown>>(),
    deleteAbsence: vi.fn<() => Promise<unknown>>(),
    getShiftExceptions: () => getShiftExceptionsMock(),
    saveShiftException: vi.fn<() => Promise<unknown>>(),
    saveShiftWeek: vi.fn<() => Promise<unknown>>(),
    deleteShiftException: vi.fn<() => Promise<unknown>>(),
  }
})
vi.mock('../api/crews', async () => {
  const { crew } = await import('./fixtures')
  return { getCrews: async () => ({ items: [crew()], total: 1, limit: 25, skip: 0 }) }
})
vi.mock('../api/shifts', async () => {
  const { shift } = await import('./fixtures')
  return { getShifts: async () => ({ items: [shift()], total: 1, limit: 25, skip: 0 }) }
})

import PeopleTable from '../components/PeopleTable.vue'

describe('PeopleTable', () => {
  it('shows each person with their crews, shift, limit and share', async () => {
    const wrapper = mountWithApp(PeopleTable)
    await flushPromises()

    const text = wrapper.text()
    expect(text).toContain('Max Member')
    expect(text).toContain('Milling')
    expect(text).toContain('Early')
    expect(text).toContain('No limit')
    expect(text).toContain('85 %')
    wrapper.unmount()
  })

  it('opens the shift exceptions of a person from the row', async () => {
    getShiftExceptionsMock.mockResolvedValue([])
    const wrapper = mountWithApp(PeopleTable, { attachTo: document.body })
    await flushPromises()

    const action = wrapper.find('button[aria-label="Shift Exceptions"]')
    expect(action.exists()).toBe(true)
    await action.trigger('click')
    await flushPromises()

    expect(getShiftExceptionsMock).toHaveBeenCalled()
    expect(document.body.textContent).toContain('Shift Exceptions of Max Member')
    wrapper.unmount()
  })
})
