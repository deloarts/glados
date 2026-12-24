// Saves an order moved on the planning board, by dragging or through Move To,
// and takes the move back on the toast's Undo. A move is binding: on a
// machine or the manual lane the order is pinned and committed for the day,
// on a pool it goes back to the scheduler. The block moves at once and shows
// as pending while the server checks and saves the move; a refusal puts it
// back. The board is read again afterwards for the dates the server gives.
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'

import { formatISODate, toDateKey, toDayKey, todayStart } from '@/core/utils/dates'
import { useAppToast } from '@/core/composables/useAppToast'
import { useErrorToast } from '@/core/composables/useErrorToast'
import { placeProductionOrder } from '../../api/placeProductionOrder'
import { updateProductionOrder } from '../../api/updateProductionOrder'
import { uncommitProductionOrder } from '../../api/uncommitProductionOrder'
import { movedOrder, placementOf, withOrderOn } from '../utils/planningBoardLanes'

import type { BoardLane } from '../utils/planningBoardLanes'
import type { PlaceProductionOrderRequest } from '../../types/productionOrdersRequest'
import type { ScheduleBoardOrderResponse, ScheduleBoardResponse } from '../../types/scheduleBoardResponse'

// How long the toast with Undo stays, longer than a plain success toast.
const UNDO_LIFE = 8000

/** An order moved from one lane to a lane and a day of the board. */
export interface BoardMove {
  order: ScheduleBoardOrderResponse
  from: BoardLane
  to: BoardLane
  day: string
}

/** Whether a move leaves the order where it is. */
export function isNoMove({ order, from, to, day }: BoardMove): boolean {
  if (from.key !== to.key) return false
  return to.poolId !== null || (order.planned_start !== null && toDayKey(order.planned_start) === day)
}

/** The board a move shows on and is read again from: the planning board store. */
export interface PlacementBoard {
  board: ScheduleBoardResponse | null
  load: () => Promise<void>
  show: (board: ScheduleBoardResponse) => void
}

export function useBoardPlacement(board: PlacementBoard) {
  const { t } = useI18n()
  const toast = useAppToast()
  const { withErrorToast } = useErrorToast()
  // The order being saved, shown as pending on the board.
  const pendingOrderId = ref<number | null>(null)

  function showOn(order: ScheduleBoardOrderResponse, lane: BoardLane): void {
    if (board.board) board.show(withOrderOn(board.board, order, lane))
  }

  // Reads the board again in the background. A failure leaves the board as
  // shown until the next live refresh.
  function refresh(): void {
    board.load().catch(() => {})
  }

  async function pending(order: ScheduleBoardOrderResponse, fn: () => Promise<void>): Promise<void> {
    pendingOrderId.value = order.order_id
    try {
      await fn()
    } finally {
      pendingOrderId.value = null
    }
  }

  /** Saves a move and offers its Undo; rejects when the server refuses it. */
  async function place(change: BoardMove): Promise<void> {
    if (isNoMove(change)) return
    const { order, from, to, day } = change
    await pending(order, async () => {
      showOn(movedOrder(order, to, day), to)
      let saved: { edit_version: number; lot_released: boolean }
      try {
        saved = await placeProductionOrder(order.order_id, {
          ...placementOf(to, day),
          expected_edit_version: order.edit_version,
        })
      } catch (e) {
        showOn(order, from)
        throw e
      } finally {
        refresh()
      }
      const placed =
        to.poolId !== null
          ? t('productionPlanning.board.move.givenBack', { lane: to.name })
          : t('productionPlanning.board.move.placed', { lane: to.name, date: formatISODate(day) })
      // A drop on a day releases a lot that was not released yet; Undo keeps
      // the release, since a release is never taken back.
      const detail =
        !order.lot_released && saved.lot_released
          ? `${placed} ${t('productionSchedule.release.dropReleased', { lot: order.lot_number })}`
          : placed
      toast.success(order.production_order_number, detail, {
        life: UNDO_LIFE,
        action: { label: t('productionPlanning.board.move.undo'), run: () => void undo(change, saved.edit_version) },
      })
    })
  }

  /** Saves a move, showing a refusal as an error toast. */
  async function move(change: BoardMove): Promise<void> {
    await withErrorToast(() => place(change), { summary: change.order.production_order_number })
  }

  // Puts the order back on the lane it came from and back to the state it
  // had: a floating order back to its pool, a committed one committed for its
  // day again, an unpinned one unpinned and a provisional one provisional. It
  // asks for its old place in the queue, which the server gives unless
  // another order took it meanwhile. A start day that has passed by now
  // becomes today.
  async function undo({ order: before, from }: BoardMove, version: number): Promise<void> {
    const id = before.order_id
    const queue_sequence = before.queue_sequence
    const today = toDateKey(todayStart())
    const notBeforeToday = (day: string | null): string => (day !== null && day > today ? day : today)
    let current = version
    const placeAt = async (placement: Omit<PlaceProductionOrderRequest, 'expected_edit_version'>) => {
      current = (await placeProductionOrder(id, { ...placement, expected_edit_version: current })).edit_version
    }
    const restore = async (): Promise<void> => {
      if (from.poolId !== null) {
        // Placing it on its likely member first commits it for its day
        // again, which giving it back to the pool keeps.
        if (before.committed_day !== null && before.trial_machine_id !== null) {
          await placeAt({ machine_id: before.trial_machine_id, day: notBeforeToday(before.committed_day) })
        }
        await placeAt({ machine_pool_id: from.poolId, queue_sequence })
      } else {
        const startDay = before.planned_start ? toDayKey(before.planned_start) : null
        await placeAt({ machine_id: from.machineId, day: notBeforeToday(startDay), queue_sequence })
        if (!before.pinned) {
          current = (await updateProductionOrder(id, { pinned: false, expected_edit_version: current })).edit_version
        }
      }
      if (before.committed_day === null) await uncommitProductionOrder(id)
      toast.success(before.production_order_number, t('productionPlanning.board.move.undone'))
    }
    // The board is read again also after a refusal, which may come halfway.
    showOn(before, from)
    await pending(before, () => withErrorToast(restore, { summary: before.production_order_number }).finally(refresh))
  }

  return { pendingOrderId, place, move }
}
