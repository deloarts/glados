import { ref, watch, type MaybeRefOrGetter, toValue } from 'vue'

import { useSequencedFetch } from '@/core/composables/useSequencedFetch'
import { getLotLearnedEstimates } from '../api/getLotLearnedEstimates'

import type { LearnedEstimate, LearningMode } from '../types/learnedEstimates'

/**
 * The learned estimate of every position of a lot, fetched once per lot and
 * again on `refresh`, such as after a position's expected complexity changed.
 * A failed fetch shows nothing, since the learned value is only a hint.
 */
export function useLotLearnedEstimates(lotId: MaybeRefOrGetter<number | null | undefined>) {
  const mode = ref<LearningMode>('off')
  const byPosition = ref(new Map<number, LearnedEstimate>())
  const { run } = useSequencedFetch(getLotLearnedEstimates)

  async function refresh(): Promise<void> {
    const id = toValue(lotId)
    if (!id) return
    const result = await run(id)
    if (!result) return
    mode.value = result.mode ?? 'off'
    byPosition.value = new Map(
      (result.positions ?? []).map((p) => [p.lot_position_id, p.estimate]),
    )
  }

  function estimateFor(positionId: number): LearnedEstimate | null {
    return byPosition.value.get(positionId) ?? null
  }

  watch(() => toValue(lotId), refresh, { immediate: true })

  return { mode, estimateFor, refresh }
}
