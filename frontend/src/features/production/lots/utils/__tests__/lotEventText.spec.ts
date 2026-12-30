import { afterEach, describe, expect, it } from 'vitest'

import { i18n, type AppLocale } from '@/core/i18n'
import deAT from '@/core/i18n/locales/de-AT'

import { lotEventText } from '../lotEventText'
import type { LotEventResponse } from '../../../types/productionLotsResponse'

function lotEvent(overrides: Partial<LotEventResponse>): LotEventResponse {
  return {
    id: 1,
    public_id: '55555555-5555-5555-5555-555555555555',
    lot_id: 1,
    occurred_at: '2026-07-01T10:00:00Z',
    actor_id: 1,
    actor_username: 'sam',
    actor_full_name: 'Sam Doe',
    event_type: 'lot_created',
    entity: 'lot',
    entity_id: null,
    summary: 'Stored summary.',
    payload: null,
    ...overrides,
  }
}

function textIn(locale: AppLocale, event: LotEventResponse): string {
  i18n.global.locale.value = locale
  return lotEventText(event, { t: i18n.global.t, locale })
}

afterEach(() => {
  i18n.global.locale.value = 'enGB'
})

describe('lotEventText', () => {
  it('describes a created lot from its payload', () => {
    const event = lotEvent({ payload: { made_item_id: 48, quantity: 3 } })

    expect(textIn('enGB', event)).toBe('Lot created with a quantity of 3.')
  })

  it('renders numbers with the decimal separator of the locale', () => {
    const event = lotEvent({ payload: { made_item_id: 48, quantity: 2.5 } })

    expect(textIn('enGB', event)).toContain('2.5')
    expect(textIn('deAT', event)).toContain(new Intl.NumberFormat('de-AT').format(2.5))
  })

  it('names both statuses of a status change by their localised labels', () => {
    const event = lotEvent({
      event_type: 'lot_status_changed',
      payload: { old_status: 'draft', new_status: 'partially_planned' },
    })
    const labels = deAT.production.lots.status

    expect(textIn('enGB', event)).toBe('Status: Draft → Partially Planned.')
    expect(textIn('deAT', event)).toBe(`Status: ${labels.draft} → ${labels.partially_planned}.`)
  })

  it('refers to a position by its id and picks the plural form from the order count', () => {
    const single = lotEvent({
      event_type: 'position_assigned_internal',
      entity: 'position',
      entity_id: 11947,
      payload: { production_order_ids: [9047] },
    })
    const several = lotEvent({ ...single, payload: { production_order_ids: [9047, 9048] } })

    expect(textIn('enGB', single)).toBe('Position #11947 assigned to production order #9047.')
    expect(textIn('enGB', several)).toBe(
      'Position #11947 assigned to production orders #9047, #9048.',
    )
  })

  it('appends a scrap reason by its localised label', () => {
    const event = lotEvent({
      event_type: 'pieces_scrapped',
      entity: 'order',
      entity_id: 9047,
      payload: { production_order_id: 9047, position_id: 5, quantity: 2, reason: 'tool_breakage' },
    })

    expect(textIn('enGB', event)).toBe('2 pcs scrapped at position #5. Reason: Tool Breakage')
  })

  it('takes a free-text reason the backend keeps only in the summary', () => {
    const event = lotEvent({
      event_type: 'lot_held',
      summary: 'Lot put on hold. Reason: waiting for drawings',
    })

    expect(textIn('enGB', event)).toBe('Lot put on hold. Reason: waiting for drawings')
    expect(textIn('deAT', event)).toBe(
      `${deAT.production.lots.detail.audit.descriptions.lot_held} Grund: waiting for drawings`,
    )
  })

  it('tells a force-complete from a plain completion by its payload', () => {
    const plain = lotEvent({ event_type: 'lot_completed', summary: 'Lot completed.' })
    const forced = lotEvent({
      event_type: 'lot_completed',
      payload: { quantity: 4, original_quantity: 6 },
      summary: 'Lot force-completed at 4.000 of 6.000 piece(s).',
    })

    expect(textIn('enGB', plain)).toBe('Lot completed.')
    expect(textIn('enGB', forced)).toBe('Lot force-completed at 4 of 6 pcs.')
  })

  it('keeps the stored summary when the payload lacks a value the text needs', () => {
    const created = lotEvent({ summary: 'Lot LOT-1 created.', payload: null })
    const status = lotEvent({
      event_type: 'lot_status_changed',
      summary: 'Status: draft → teleported.',
      payload: { old_status: 'draft', new_status: 'teleported' },
    })
    const updated = lotEvent({ event_type: 'lot_updated', summary: 'Lot updated:\n  • note' })

    expect(textIn('enGB', created)).toBe('Lot LOT-1 created.')
    expect(textIn('enGB', status)).toBe('Status: draft → teleported.')
    expect(textIn('enGB', updated)).toBe('Lot updated:\n  • note')
  })

  it('names both methods of a changed inspection method, and keeps the plain text for other edits', () => {
    const changed = lotEvent({
      event_type: 'step_updated',
      entity: 'step',
      entity_id: 12,
      payload: { old_inspection_method_name: 'Visual', new_inspection_method_name: 'CMM' },
    })

    expect(textIn('enGB', changed)).toBe('Inspection method of step #12 changed from Visual to CMM.')
    expect(textIn('enGB', { ...changed, payload: null })).toBe('Step #12 updated.')
  })

  it('names the file of a deleted measurement report', () => {
    const event = lotEvent({
      event_type: 'evidence_file_deleted',
      entity: 'order',
      entity_id: 5,
      payload: { file_name: 'cmm.pdf' },
    })

    expect(textIn('enGB', event)).toBe('Measurement report cmm.pdf deleted from production order #5.')
    expect(textIn('deAT', event)).toContain('cmm.pdf')
  })
})
