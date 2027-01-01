import { extractApiError, extractApiErrorCode } from '@/core/utils/errors'

/** The message of a failed save of a meeting or a todo: the translation for
 * a known code, else the backend's detail, else the general one. */
export function meetingErrorMessage(err: unknown, t: (key: string) => string): string {
  if (extractApiErrorCode(err) === 'ContactReadRequiredError') {
    return t('meetings.errors.contactReadRequired')
  }
  return extractApiError(err) ?? t('meetings.errors.unknown')
}
