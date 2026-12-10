import { describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'

import { mountWithApp } from '@/test-utils/mountWithApp'

import type {
  PersonShiftExceptionRequest,
  PersonShiftExceptionResponse,
  PersonShiftWeekRequest,
} from '../types/crewTypes'

function exception(
  overrides: Partial<PersonShiftExceptionResponse> = {},
): PersonShiftExceptionResponse {
  return {
    id: 9,
    public_id: '99999999-9999-9999-9999-999999999999',
    user_id: 7,
    exception_date: '2026-03-02',
    shift_id: 3,
    extra_minutes: 45,
    entered_by_id: 5,
    entered_by_full_name: 'Lea Lead',
    created: '2026-03-01T08:00:00Z',
    ...overrides,
  }
}

const getShiftExceptionsMock = vi.fn<() => Promise<PersonShiftExceptionResponse[]>>()
const saveShiftExceptionMock =
  vi.fn<
    (userId: number, payload: PersonShiftExceptionRequest) => Promise<PersonShiftExceptionResponse>
  >()
const saveShiftWeekMock =
  vi.fn<
    (userId: number, payload: PersonShiftWeekRequest) => Promise<PersonShiftExceptionResponse[]>
  >()

vi.mock('../api/people', () => ({
  getShiftExceptions: () => getShiftExceptionsMock(),
  saveShiftException: (userId: number, payload: PersonShiftExceptionRequest) =>
    saveShiftExceptionMock(userId, payload),
  saveShiftWeek: (userId: number, payload: PersonShiftWeekRequest) =>
    saveShiftWeekMock(userId, payload),
  deleteShiftException: vi.fn<() => Promise<void>>(),
}))

import PersonShiftExceptionsDialog from '../components/PersonShiftExceptionsDialog.vue'
import { MEMBER_ID, person, shift } from './fixtures'

function button(label: string): HTMLButtonElement | undefined {
  return [...document.body.querySelectorAll<HTMLButtonElement>('button')].find((b) =>
    b.textContent?.includes(label),
  )
}

function open(canEdit: boolean) {
  return mountWithApp(PersonShiftExceptionsDialog, {
    attachTo: document.body,
    props: { visible: true, person: person(), shifts: [shift()], canEdit },
  })
}

describe('PersonShiftExceptionsDialog', () => {
  it('lists the exceptions and keeps the actions disabled without the right', async () => {
    getShiftExceptionsMock.mockResolvedValue([exception()])
    const wrapper = open(false)
    await flushPromises()

    expect(getShiftExceptionsMock).toHaveBeenCalled()
    const text = document.body.textContent ?? ''
    expect(text).toContain('Early')
    expect(text).toContain('45 min')
    expect(text).toContain('Lea Lead')
    expect(button('Save Exception')?.disabled).toBe(true)
    expect(button('Set Week')?.disabled).toBe(true)
    wrapper.unmount()
  })

  it('puts a listed exception into the form and saves it on its day', async () => {
    getShiftExceptionsMock.mockResolvedValue([exception()])
    saveShiftExceptionMock.mockResolvedValue(exception())
    const wrapper = open(true)
    await flushPromises()

    document.body
      .querySelector<HTMLButtonElement>('button[aria-label="Edit Exception"]')
      ?.click()
    await flushPromises()
    expect(button('Save Exception')?.disabled).toBe(false)
    document.body.querySelector<HTMLFormElement>('form.day-form')?.requestSubmit()
    await flushPromises()

    expect(saveShiftExceptionMock).toHaveBeenCalledWith(MEMBER_ID, {
      exception_date: '2026-03-02',
      shift_id: 3,
      extra_minutes: 45,
    })
    wrapper.unmount()
  })

  it('sets a shift for the week of any day picked', async () => {
    getShiftExceptionsMock.mockResolvedValue([])
    saveShiftWeekMock.mockResolvedValue([exception({ extra_minutes: null })])
    const wrapper = open(true)
    await flushPromises()

    const pickers = wrapper.findAllComponents({ name: 'DatePicker' })
    const selects = wrapper.findAllComponents({ name: 'Select' })
    pickers[3]?.vm.$emit('update:modelValue', new Date(2026, 2, 4))
    selects[1]?.vm.$emit('update:modelValue', 3)
    await flushPromises()
    expect(document.body.textContent).toContain('week of')
    document.body.querySelector<HTMLFormElement>('form.week-form')?.requestSubmit()
    await flushPromises()

    expect(saveShiftWeekMock).toHaveBeenCalledWith(MEMBER_ID, {
      week_date: '2026-03-04',
      shift_id: 3,
    })
    expect(document.body.textContent).toContain('Early')
    wrapper.unmount()
  })
})
