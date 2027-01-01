import type { NotificationResponse } from '../types/notificationTypes'

/**
 * The page a notification links to. A meeting opens through its redirect,
 * which finds the meeting's project or product, and a project opens its page.
 */
export function notificationLink(notification: NotificationResponse): string | null {
  if (notification.meeting_id) return `/meetings/${notification.meeting_id}`
  if (notification.project_id) return `/workspace/projects/${notification.project_id}`
  return null
}
