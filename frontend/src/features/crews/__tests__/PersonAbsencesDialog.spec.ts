import { describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'

import { mountWithApp } from '@/test-utils/mountWithApp'

import type { PersonAbsenceResponse } from '../types/crewTypes'

const absence: PersonAbsenceResponse = {
  id: 9,
  public_id: '99999999-9999-9999-9999-999999999999',
  user_id: 7,
  absence_date: '2026-03-02',
  minutes: null,
  entered_by_id: 5,
  entered_by_full_name: 'Lea Lead',
  created: '2026-03-01T08:00:00Z',
}

const getAbsencesMock = vi.fn<() => Promise<PersonAbsenceResponse[]>>()

vi.mock('../api/people', () => ({
  getAbsences: () => getAbsencesMock(),
  saveAbsence: vi.fn<() => Promise<unknown>>(),
  deleteAbsence: vi.fn<() => Promise<unknown>>(),
}))

import PersonAbsencesDialog from '../components/PersonAbsencesDialog.vue'
import { person } from './fixtures'

describe('PersonAbsencesDialog', () => {
  it('lists the person\'s absences and offers adding only with the right', async () => {
    getAbsencesMock.mockResolvedValue([absence])
    const wrapper = mountWithApp(PersonAbsencesDialog, {
      attachTo: document.body,
      props: { visible: true, person: person(), canEdit: false },
    })
    await flushPromises()

    expect(getAbsencesMock).toHaveBeenCalled()
    expect(document.body.textContent).toContain('Lea Lead')
    expect(document.body.textContent).toContain('Whole day')
    const add = [...document.body.querySelectorAll<HTMLButtonElement>('button')].find((b) =>
      b.textContent?.includes('Add Absence'),
    )
    expect(add?.disabled).toBe(true)
    wrapper.unmount()
  })
})
