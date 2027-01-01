import { reactive, watch } from 'vue'

import { getLot } from '../../api/getLot'
import { updateLotStep } from '../api/updateLotStep'
import { rowKey } from './useManageProductionSubmit'

import type { SelectedItem } from '../stores/productionLotsSelectionStore'
import type { LotStepResponse } from '../../types/productionLotsResponse'

export interface StepTimesForm {
  estimated_setup_minutes: number | null
  estimated_minutes_per_piece: number | null
  unattended_share: number | null
}

const TIME_FIELDS = [
  'estimated_setup_minutes',
  'estimated_minutes_per_piece',
  'unattended_share',
] as const satisfies readonly (keyof StepTimesForm)[]

function timesOf(step: LotStepResponse): StepTimesForm {
  return {
    estimated_setup_minutes: step.estimated_setup_minutes ?? null,
    estimated_minutes_per_piece: step.estimated_minutes_per_piece ?? null,
    unattended_share: step.unattended_share ?? null,
  }
}

function changedTimes(edited: StepTimesForm, base: StepTimesForm): Partial<StepTimesForm> {
  return Object.fromEntries(
    TIME_FIELDS.filter((field) => edited[field] !== base[field]).map((field) => [
      field,
      edited[field],
    ]),
  )
}

// The times typed for the steps of the selected rows, by row key and step id.
// They start at the step's own times and are dropped with their row.
export function useRowStepTimes(items: () => SelectedItem[]) {
  const rowTimes = reactive<Record<string, Record<number, StepTimesForm>>>({})

  watch(
    items,
    (selected) => {
      const keys = new Set(selected.map(rowKey))
      for (const key of Object.keys(rowTimes)) {
        if (!keys.has(key)) delete rowTimes[key]
      }
      for (const item of selected) {
        rowTimes[rowKey(item)] ??= Object.fromEntries(
          (item.position.steps ?? []).map((step) => [step.id, timesOf(step)]),
        )
      }
    },
    { immediate: true },
  )

  // Writes the changed times of a row. An update replaces the whole step, so
  // the lot is read again first: the selection can be older than somebody
  // else's edit, and only the fields typed here may change. Calls `onSaved`
  // after each step written, since a later one can still fail.
  async function saveTimes(item: SelectedItem, onSaved: () => void): Promise<void> {
    const edited = rowTimes[rowKey(item)] ?? {}
    const changes = (item.position.steps ?? []).flatMap((step) => {
      const times = edited[step.id]
      const patch = times ? changedTimes(times, timesOf(step)) : {}
      return Object.keys(patch).length > 0 ? [{ step, patch }] : []
    })
    if (changes.length === 0) return

    const lot = await getLot(item.lotId)
    const current = new Map(
      (lot.positions ?? []).flatMap((p) => p.steps ?? []).map((step) => [step.id, step]),
    )
    for (const { step, patch } of changes) {
      const base = current.get(step.id) ?? step
      const times = { ...timesOf(base), ...patch }
      // Already saved, for example by a try whose assignment then failed.
      if (Object.keys(changedTimes(times, timesOf(base))).length === 0) continue
      await updateLotStep(item.lotId, step.id, {
        role: base.role,
        fabrication_method_id: base.fabrication_method_id,
        inspection_method_id: base.inspection_method_id,
        note: base.note,
        ...times,
      })
      onSaved()
    }
  }

  return { rowTimes, saveTimes }
}
