import { describe, expect, it } from 'vitest'

import { i18n } from '@/core/i18n'
import { meetingErrorMessage } from '../utils/meetingErrors'

const t = i18n.global.t

function apiError(data: unknown) {
  return { isAxiosError: true, response: { status: 403, data } }
}

describe('meetingErrorMessage', () => {
  it('translates the refusal to name a contact without Read Contacts', () => {
    const err = apiError({ code: 'ContactReadRequiredError', detail: 'English detail' })
    expect(meetingErrorMessage(err, t)).toBe(t('meetings.errors.contactReadRequired'))
  })

  it('falls back to the general message', () => {
    expect(meetingErrorMessage(new Error('boom'), t)).toBe(t('meetings.errors.unknown'))
  })
})
