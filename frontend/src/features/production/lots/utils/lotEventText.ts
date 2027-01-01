import { localeTag } from '@/core/utils/dates'
import { SCRAP_REASONS, scrapReasonLabelKey, type ScrapReason } from '@/shared/utils/scrapReasons'
import type { AppLocale } from '@/core/i18n'

import { LOT_STATUSES } from '../../utils/lotStatus'
import type { LotEventResponse, LotEventType, LotStatus } from '../../types/productionLotsResponse'

// The backend stores each lot event's summary as an English audit record.
// The UI shows a localised sentence instead, built from the event's type,
// payload and entity id, and keeps the stored summary for any event whose
// payload lacks a value its sentence needs, so an older row never renders
// blank.

const KEY = 'production.lots.detail.audit.descriptions'

interface LotEventTextI18n {
  t: (key: string, named?: Record<string, unknown>, plural?: number) => string
  locale: AppLocale
}

interface Message {
  key: string
  params?: Record<string, string>
  // Picks the singular or plural form of a message that has both.
  count?: number
  // Appended as "Reason: ..." after the sentence.
  reason?: string | null
}

interface EventReader {
  // The entity id with a leading "#", the only reference most events carry.
  ref: string | null
  num: (key: string) => string | null
  // A list of numbers, joined with " / ".
  nums: (key: string) => string | null
  text: (key: string) => string | null
  id: (key: string) => string | null
  ids: (key: string) => string[] | null
  scrapReason: (key: string) => string | null
  lotStatus: (key: string) => string | null
}

type Template = (read: EventReader) => Message | null

// The message, or null when any parameter is missing.
function message(
  key: string,
  params: Record<string, string | null> = {},
  extra: Omit<Message, 'key' | 'params'> = {},
): Message | null {
  if (Object.values(params).some((value) => value === null)) return null
  return { key, params: params as Record<string, string>, ...extra }
}

function plural(key: string, list: string[] | null, params: Record<string, string | null>) {
  if (!list || list.length === 0) return null
  return message(key, { ...params, list: list.join(', ') }, { count: list.length })
}

const TEMPLATES: Partial<Record<LotEventType, Template>> = {
  lot_created: (r) => message('lot_created', { quantity: r.num('quantity') }),
  lot_material_source_switched: () => message('lot_material_source_switched'),
  lot_canceled: () => message('lot_canceled'),
  // The reconciler writes a plain completion, a force-complete carries the
  // quantities it closed at.
  lot_completed: (r) =>
    r.num('original_quantity') === null
      ? message('lot_completed')
      : message('lot_force_completed', {
          quantity: r.num('quantity'),
          originalQuantity: r.num('original_quantity'),
        }),
  lot_held: () => message('lot_held'),
  lot_resumed: () => message('lot_resumed'),
  lot_released: () => message('lot_released'),
  lot_scrapped: () => message('lot_scrapped'),
  lot_status_changed: (r) =>
    message('lot_status_changed', { from: r.lotStatus('old_status'), to: r.lotStatus('new_status') }),
  lot_source_approved: () => message('lot_source_approved'),
  lot_source_rejected: () => message('lot_source_rejected'),
  lot_closed_short: (r) =>
    message('lot_closed_short', { rejected: r.num('rejected'), quantity: r.num('new_quantity') }),
  rework_lot_created: (r) =>
    message('rework_lot_created', { lotNumber: r.text('lot_number'), quantity: r.num('quantity') }),
  replacement_lot_created: (r) =>
    message('replacement_lot_created', {
      lotNumber: r.text('lot_number'),
      quantity: r.num('quantity'),
    }),
  replacement_skipped: (r) => message('replacement_skipped', { quantity: r.num('quantity') }),
  pieces_scrapped: (r) =>
    message(
      'pieces_scrapped',
      { quantity: r.num('quantity'), position: r.id('position_id') },
      { reason: r.scrapReason('reason') },
    ),
  pieces_lost_at_receipt: (r) =>
    message(
      'pieces_lost_at_receipt',
      { quantity: r.num('quantity') },
      { reason: r.scrapReason('reason') },
    ),
  wip_dropped: (r) =>
    message('wip_dropped', { pieces: r.num('pieces'), sequence: r.num('position_sequence') }),
  raw_material_left_over: (r) =>
    message('raw_material_left_over', { quantity: r.num('quantity'), unit: r.text('unit') }),
  // Written both by a regroup and by a saved step structure.
  positions_regrouped: () => message('positions_regrouped'),
  position_appended: (r) => message('position_appended', { position: r.ref }),
  position_assigned_external: (r) =>
    message('position_assigned_external', { position: r.ref, order: r.id('order_id') }),
  position_unassigned_external: (r) => message('position_unassigned_external', { position: r.ref }),
  position_provision_recorded: (r) =>
    message('position_provision_recorded', { position: r.ref, quantity: r.num('quantity') }),
  position_assigned_internal: (r) =>
    plural('position_assigned_internal', r.ids('production_order_ids'), { position: r.ref }),
  step_added: (r) => message('step_added', { step: r.ref }),
  // A changed inspection method is named, since it decides how the pieces
  // were checked.
  step_updated: (r) =>
    message('step_method_changed', {
      step: r.ref,
      from: r.text('old_inspection_method_name'),
      to: r.text('new_inspection_method_name'),
    }) ?? message('step_updated', { step: r.ref }),
  step_deleted: (r) => message('step_deleted', { step: r.ref }),
  steps_reordered: () => message('steps_reordered'),
  order_started: (r) => message('order_started', { order: r.ref }),
  order_paused: (r) => message('order_paused', { order: r.ref }),
  order_canceled: (r) => message('order_canceled', { order: r.ref }),
  order_split: (r) => message('order_split', { order: r.ref, quantities: r.nums('quantities') }),
  order_merged: (r) =>
    plural('order_merged', r.ids('merged_production_order_ids'), {
      order: r.ref,
      quantity: r.num('quantity'),
    }),
  order_completion_recorded: (r) =>
    message('order_completion_recorded', { order: r.ref, quantity: r.num('quantity') }),
  order_completion_reversed: (r) =>
    message(
      'order_completion_reversed',
      { order: r.ref, quantity: r.num('quantity') },
      { reason: r.text('reason') },
    ),
  inspection_recorded: (r) =>
    message(
      'inspection_recorded',
      {
        order: r.ref,
        method: r.text('inspection_method_name'),
        accepted: r.num('quantity_accepted'),
        rejected: r.num('quantity_rejected'),
      },
      { reason: r.scrapReason('reject_reason') },
    ),
  evidence_file_deleted: (r) =>
    message('evidence_file_deleted', { order: r.ref, file: r.text('file_name') }),
}

// Events whose free-text reason the backend writes only into the summary,
// always as its last sentence "Reason: ...".
const REASON_IN_SUMMARY = new Set<string>([
  'lot_canceled',
  'lot_completed',
  'lot_held',
  'lot_source_rejected',
  'order_paused',
  'order_canceled',
])

function reasonFromSummary(summary: string): string | null {
  return /\bReason: ([\s\S]+)$/.exec(summary)?.[1]?.trim() || null
}

function formatId(value: unknown): string | null {
  return typeof value === 'number' ? `#${value}` : null
}

function reader(event: LotEventResponse, { t, locale }: LotEventTextI18n): EventReader {
  const payload: Record<string, unknown> = event.payload ?? {}
  const numberFormat = new Intl.NumberFormat(localeTag(locale), { maximumFractionDigits: 3 })
  const formatNumber = (value: unknown) =>
    typeof value === 'number' && Number.isFinite(value) ? numberFormat.format(value) : null
  return {
    ref: formatId(event.entity_id),
    num: (key) => formatNumber(payload[key]),
    nums: (key) => {
      const value = payload[key]
      const numbers = Array.isArray(value) ? value.map(formatNumber) : []
      return numbers.length > 0 && numbers.every((n) => n !== null) ? numbers.join(' / ') : null
    },
    text: (key) => {
      const value = payload[key]
      return typeof value === 'string' && value.trim() !== '' ? value : null
    },
    id: (key) => formatId(payload[key]),
    ids: (key) => {
      const value = payload[key]
      const ids = Array.isArray(value) ? value.map(formatId) : []
      return ids.every((id) => id !== null) ? (ids as string[]) : null
    },
    scrapReason: (key) => {
      const value = payload[key]
      if (typeof value !== 'string' || value === '') return null
      return SCRAP_REASONS.includes(value as ScrapReason)
        ? t(scrapReasonLabelKey(value as ScrapReason))
        : value
    },
    lotStatus: (key) => {
      const value = payload[key]
      return LOT_STATUSES.includes(value as LotStatus)
        ? t(`production.lots.status.${value as LotStatus}`)
        : null
    },
  }
}

// The event's description in the UI language, or its stored summary when
// no localised sentence can be built for it.
export function lotEventText(event: LotEventResponse, i18n: LotEventTextI18n): string {
  const built = TEMPLATES[event.event_type]?.(reader(event, i18n))
  if (!built) return event.summary

  const key = `${KEY}.${built.key}`
  const params = built.params ?? {}
  const sentence =
    built.count === undefined ? i18n.t(key, params) : i18n.t(key, params, built.count)
  const reason =
    built.reason ??
    (REASON_IN_SUMMARY.has(event.event_type) ? reasonFromSummary(event.summary) : null)
  return reason ? `${sentence} ${i18n.t(`${KEY}.reason`, { reason })}` : sentence
}
