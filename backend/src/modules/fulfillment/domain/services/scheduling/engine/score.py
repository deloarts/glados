"""What a dated schedule costs, and how two schedules of one snapshot differ.

The score is one fixed set of terms until planners pick presets: the orders
that end past their lot's target date, the days by which each lot's pieces
are ready after its target date, summed over the lots, the orders left
undated, and the windows that overlap another on their machine. Lower is
better in every term. The comparison lines up the orders of two results by
id, for the shadow run that sets the engine beside the walk.
"""

from dataclasses import dataclass
from datetime import date
from datetime import datetime

from src.modules.fulfillment.domain.policies.wait_after import ready_after_wait
from src.modules.fulfillment.domain.services.scheduling._shared import day_of
from src.modules.fulfillment.domain.services.scheduling.engine.snapshot import EngineSnapshot
from src.modules.fulfillment.domain.services.scheduling.forward_walk import ScheduleWalkResult
from src.modules.fulfillment.domain.services.scheduling.walk_context import ScheduledOrder
from src.modules.fulfillment.domain.value_objects.production_status import ProductionOrderStatus
from src.modules.fulfillment.domain.value_objects.schedule_conflict import ScheduleConflictReason
from src.shared_kernel.domain.services.clock import as_utc


@dataclass(frozen=True)
class PlanScore:
    late_orders: int
    late_lot_days: int
    undated_orders: int
    overlaps: int


@dataclass(frozen=True)
class PlanComparison:
    """How a candidate schedule differs from a reference one. An order
    counts as moved when either end differs; the shifts are the candidate's
    start minus the reference's, over the orders both dated."""

    orders: int
    moved: int
    dated_only_in_reference: int
    dated_only_in_candidate: int
    started_earlier: int
    started_later: int
    largest_shift_minutes: int
    mean_shift_minutes: float
    lots_finishing_earlier: int
    lots_finishing_later: int


def score_schedule(snapshot: EngineSnapshot, result: ScheduleWalkResult) -> PlanScore:
    contexts = {ctx.order_id: ctx for ctx in snapshot.contexts()}
    placements = result.all_orders()
    late_orders = sum(
        1 for s in placements if ScheduleConflictReason.PAST_TARGET_DATE.value in s.conflicts
    )
    overlaps = sum(
        1 for s in placements if ScheduleConflictReason.WINDOW_OVERLAP.value in s.conflicts
    )
    undated = sum(
        1
        for s in placements
        if s.planned_start is None and contexts[s.order_id].status != ProductionOrderStatus.PAUSED
    )
    late_lot_days = 0
    targets: dict[int, date] = {}
    for ctx in contexts.values():
        if ctx.lot_id is not None and ctx.target_date is not None:
            targets[ctx.lot_id] = ctx.target_date
    for lot_id, finish in _lot_finish_days(snapshot, result).items():
        target = targets.get(lot_id)
        if target is not None and finish > target:
            late_lot_days += (finish - target).days
    return PlanScore(late_orders, late_lot_days, undated, overlaps)


def compare_schedules(
    snapshot: EngineSnapshot, reference: ScheduleWalkResult, candidate: ScheduleWalkResult
) -> PlanComparison:
    before = {s.order_id: s for s in reference.all_orders()}
    after = {s.order_id: s for s in candidate.all_orders()}
    moved = only_reference = only_candidate = earlier = later = 0
    shifts: list[int] = []
    for order_id in sorted(set(before) | set(after)):
        old, new = before.get(order_id), after.get(order_id)
        if _window(old) != _window(new):
            moved += 1
        old_start = old.planned_start if old is not None else None
        new_start = new.planned_start if new is not None else None
        if old_start is not None and new_start is None:
            only_reference += 1
        elif old_start is None and new_start is not None:
            only_candidate += 1
        elif old_start is not None and new_start is not None:
            shift = round((as_utc(new_start) - as_utc(old_start)).total_seconds() / 60)
            shifts.append(shift)
            earlier += shift < 0
            later += shift > 0
    lots_before = _lot_finish_days(snapshot, reference)
    lots_after = _lot_finish_days(snapshot, candidate)
    common = set(lots_before) & set(lots_after)
    return PlanComparison(
        orders=len(set(before) | set(after)),
        moved=moved,
        dated_only_in_reference=only_reference,
        dated_only_in_candidate=only_candidate,
        started_earlier=earlier,
        started_later=later,
        largest_shift_minutes=max((abs(s) for s in shifts), default=0),
        mean_shift_minutes=round(sum(abs(s) for s in shifts) / len(shifts), 1) if shifts else 0.0,
        lots_finishing_earlier=sum(1 for lot in common if lots_after[lot] < lots_before[lot]),
        lots_finishing_later=sum(1 for lot in common if lots_after[lot] > lots_before[lot]),
    )


def _window(scheduled: ScheduledOrder | None) -> tuple[datetime | None, datetime | None]:
    if scheduled is None:
        return None, None
    start = as_utc(scheduled.planned_start) if scheduled.planned_start is not None else None
    end = as_utc(scheduled.planned_end) if scheduled.planned_end is not None else None
    return start, end


def _lot_finish_days(snapshot: EngineSnapshot, result: ScheduleWalkResult) -> dict[int, date]:
    """The tenant day each lot's dated orders have their pieces ready, the
    latest planned end plus the wait after the order's position."""
    contexts = {ctx.order_id: ctx for ctx in snapshot.contexts()}
    finishes: dict[int, date] = {}
    for scheduled in result.all_orders():
        ctx = contexts.get(scheduled.order_id)
        if ctx is None or ctx.lot_id is None or scheduled.planned_end is None:
            continue
        ready = day_of(ready_after_wait(scheduled.planned_end, ctx.wait_after_minutes), ctx.zone)
        known = finishes.get(ctx.lot_id)
        finishes[ctx.lot_id] = max(known, ready) if known is not None else ready
    return finishes
