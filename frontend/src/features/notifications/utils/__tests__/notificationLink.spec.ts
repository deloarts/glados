import { expect, it } from 'vitest'

import type { NotificationResponse } from '../../types/notificationTypes'
import { notificationLink } from '../notificationLink'

it.each([
  [{ meeting_id: 4, project_id: 9 }, '/meetings/4'],
  [{ meeting_id: null, project_id: 9 }, '/workspace/projects/9'],
  [{ meeting_id: null, project_id: null }, null],
])('leads %o to %s', (ids, link) => {
  expect(notificationLink(ids as NotificationResponse)).toBe(link)
})
