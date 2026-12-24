"""The rules one order is placed with, read by the constructive engine
(engine/repair.py) and by Auto-Plan's placement trials, so both date an
order the same way from the same inputs.

place_on_queue places one order against a known cursor, and
best_member_placement picks a pool's member for it; the conflict helpers
turn a placement and an order's context into the flags the board shows.
Every day compared here is a day of the tenant's timezone, which each
context carries as `zone`.
"""

from collections.abc import Iterable
from collections.abc import Mapping
from collections.abc import Sequence
from dataclasses import dataclass
from dataclasses import replace
from datetime import date
from datetime import datetime

from src.modules.fulfillment.domain.errors import NoWorkingTimeError
from src.modules.fulfillment.domain.policies.wait_after import ready_after_wait
from src.modules.fulfillment.domain.services.scheduling._shared import as_day
from src.modules.fulfillment.domain.services.scheduling._shared import day_of
from src.modules.fulfillment.domain.services.scheduling._shared import day_start
from src.modules.fulfillment.domain.services.scheduling.earliest_start import compute_earliest_start
from src.modules.fulfillment.domain.services.scheduling.machine_calendar import MachineCalendar
from src.modules.fulfillment.domain.services.scheduling.machine_calendar import place
from src.modules.fulfillment.domain.services.scheduling.placement_reason import PlacementReason
from src.modules.fulfillment.domain.services.scheduling.placement_reason import queued_reason
from src.modules.fulfillment.domain.services.scheduling.placement_reason import running_reason
from src.modules.fulfillment.domain.services.scheduling.walk_context import OrderSchedulingContext
from src.modules.fulfillment.domain.services.scheduling.walk_context import ScheduledOrder
from src.modules.fulfillment.domain.value_objects.production_status import (
    TERMINAL_PRODUCTION_ORDER_STATUSES,
)
from src.modules.fulfillment.domain.value_objects.production_status import ProductionOrderStatus
from src.modules.fulfillment.domain.value_objects.schedule_conflict import ScheduleConflictReason
from src.shared_kernel.domain.services.clock import as_utc


def static_order_conflicts(ctx: OrderSchedulingContext) -> list[str]:
    conflicts: list[str] = []
    if ctx.capability_mismatch:
        conflicts.append(ScheduleConflictReason.CAPABILITY_MISMATCH.value)
    if ctx.uncategorized_step:
        conflicts.append(ScheduleConflictReason.UNCATEGORIZED_STEP.value)
    if ctx.position_not_fully_queued:
        conflicts.append(ScheduleConflictReason.POSITION_NOT_FULLY_QUEUED.value)
    if ctx.time_estimate_source == "missing":
        conflicts.append(ScheduleConflictReason.MISSING_TIME_ESTIMATE.value)
    elif ctx.time_estimate_source == "budget":
        conflicts.append(ScheduleConflictReason.ESTIMATE_FROM_TIME_BUDGET.value)
    # Terminal orders have nothing left to block and are never flagged.
    if ctx.stale_external_predecessor and ctx.status not in TERMINAL_PRODUCTION_ORDER_STATUSES:
        conflicts.append(ScheduleConflictReason.EXTERNAL_DATE_BEFORE_PREDECESSOR.value)
    if ctx.machine_down and ctx.status not in TERMINAL_PRODUCTION_ORDER_STATUSES:
        conflicts.append(ScheduleConflictReason.MACHINE_DOWN.value)
    if ctx.setup_assessed_for_other_predecessor:
        conflicts.append(ScheduleConflictReason.SETUP_ASSESSED_FOR_OTHER_PREDECESSOR.value)
    # Flagged here so it also reaches schedule_unassigned_orders.
    if (
        not ctx.upstream_input_available
        and ctx.position_sequence > 1
        and ctx.status not in TERMINAL_PRODUCTION_ORDER_STATUSES
    ):
        conflicts.append(ScheduleConflictReason.WAITING_ON_PREDECESSOR.value)
    # Sequence 1's upstream is raw material, so it gets its own badge.
    elif (
        not ctx.upstream_input_available
        and ctx.position_sequence <= 1
        and ctx.status not in TERMINAL_PRODUCTION_ORDER_STATUSES
    ):
        conflicts.append(ScheduleConflictReason.WAITING_ON_MATERIAL.value)
    return conflicts


def with_waiting_and_target_flags(
    conflicts: list[str],
    ctx: OrderSchedulingContext,
    planned_end: datetime | None,
    now: datetime,
) -> list[str]:
    """Adds the flags that compare a day: waiting while the predecessor's
    ready day lies after today, and past the target date while the pieces
    are ready on a later day, the planned end plus the wait after the
    order's position. Both days are the tenant's, so in Vienna an order
    ending at 23:30 UTC on its target date ends on the next local day and
    is late."""
    result = list(conflicts)
    # static_order_conflicts may already have flagged the same blockage.
    if (
        ctx.predecessor_ready_at is not None
        and ctx.predecessor_ready_at > day_of(now, ctx.zone)
        and ScheduleConflictReason.WAITING_ON_PREDECESSOR.value not in result
    ):
        result.append(ScheduleConflictReason.WAITING_ON_PREDECESSOR.value)
    if (
        ctx.target_date is not None
        and planned_end is not None
        and day_of(ready_after_wait(planned_end, ctx.wait_after_minutes), ctx.zone)
        > ctx.target_date
    ):
        result.append(ScheduleConflictReason.PAST_TARGET_DATE.value)
    return result


def is_unplannable_for_missing_material(ctx: OrderSchedulingContext) -> bool:
    """True for a non-terminal sequence-1 order whose raw material has
    neither arrived nor a delivery forecast. The walk leaves it undated and
    Auto-Plan skips it with a reported reason."""
    return (
        ctx.position_sequence <= 1
        and not ctx.upstream_input_available
        and ctx.material_ready_at is None
        and ctx.status not in TERMINAL_PRODUCTION_ORDER_STATUSES
    )


def is_running_order(ctx: OrderSchedulingContext) -> bool:
    return ctx.status == ProductionOrderStatus.IN_PROGRESS and ctx.actual_start is not None


def running_since_moment(ctx: OrderSchedulingContext) -> datetime | None:
    """When a started order last began running: the later of its first start
    and its latest resume. None before the first start."""
    if ctx.actual_start is None:
        return None
    if ctx.last_resumed_at is None:
        return as_utc(ctx.actual_start)
    return max(as_utc(ctx.actual_start), as_utc(ctx.last_resumed_at))


def earliest_start_days(
    ctx: OrderSchedulingContext,
) -> tuple[date | None, date | None, date | None]:
    """The not_before and predecessor days and the earliest start day of
    ctx, each a day of the tenant's timezone. A moment that reached a date
    field, such as an actual delivery as material readiness, is reduced to
    its day there before the days are compared."""
    not_before = as_day(ctx.not_before, ctx.zone)
    predecessor_ready_at = as_day(ctx.predecessor_ready_at, ctx.zone)
    material_ready_at = as_day(ctx.material_ready_at, ctx.zone)
    return (
        not_before,
        predecessor_ready_at,
        compute_earliest_start(not_before, predecessor_ready_at, material_ready_at),
    )


@dataclass(frozen=True)
class KeptWindow:
    """The window a running or pinned order keeps on its machine whatever
    the machine's cursor. Every other order on the machine is placed around
    it, so a planner's pin far ahead leaves the time before it usable."""

    order_id: int
    start: datetime
    end: datetime


@dataclass(frozen=True)
class QueuePlacement:
    """One order placed on its queue: the window, the cursor for the next
    order, and why the placement is flagged. `no_working_time` says the
    calendar holds no working time for the order; `overlap` says a running
    order starts before the previous order ends or a pinned window overlaps
    another kept window, and `before_predecessor` that it starts before its
    predecessor is ready."""

    planned_start: datetime | None
    planned_end: datetime | None
    next_cursor: datetime | None
    no_working_time: bool = False
    overlap: bool = False
    before_predecessor: bool = False
    # What set the start, for the planner (placement_reason.py).
    reason: PlacementReason | None = None


def place_on_queue(
    ctx: OrderSchedulingContext,
    cursor: datetime | None,
    calendar: MachineCalendar,
    now: datetime,
    kept: Sequence[KeptWindow] = (),
) -> QueuePlacement:
    """Places one order against an already-known cursor and the windows
    `kept` on its machine.

    PAUSED orders consume no capacity. A running order anchors at its
    latest start or resume, which may lie in the past, and ends no earlier
    than its progress forecasts (running_window); it never moves the cursor
    backwards, and one that starts before the cursor is flagged as an
    overlap. A pinned order keeps its window and leaves the cursor where it
    is, since the orders around it are placed around its kept window; it is
    flagged as an overlap when another kept window crosses it. A queued
    order that would cross a kept window starts after it instead, whole,
    never split around it. An order whose predecessor chain is unknown (with nothing
    waiting at its step), or a sequence-1 order with neither raw material
    nor a delivery forecast, stays undated, because a date floored at the
    cursor would be fiction. A queued order is placed at the latest of the
    cursor, its earliest start and now, so a readiness date in the past
    never plans it in the past. An earliest start day begins at the
    tenant's local midnight. A calendar without working time leaves the
    order undated and flagged.
    """
    if ctx.status == ProductionOrderStatus.PAUSED:
        return QueuePlacement(None, None, cursor, reason=PlacementReason(kind="undated"))

    running_since = running_since_moment(ctx)
    if ctx.status == ProductionOrderStatus.IN_PROGRESS and running_since is not None:
        try:
            planned_start, planned_end, overrun = running_window(ctx, running_since, calendar, now)
        except NoWorkingTimeError:
            return QueuePlacement(
                None, None, cursor, no_working_time=True, reason=PlacementReason(kind="undated")
            )
        running = running_reason(ctx, overrun)
        if cursor is None:
            return QueuePlacement(planned_start, planned_end, planned_end, reason=running)
        cursor = as_utc(cursor)
        return QueuePlacement(
            planned_start,
            planned_end,
            max(cursor, planned_end),
            overlap=planned_start < cursor,
            reason=running,
        )

    if (
        ctx.pinned
        and ctx.existing_planned_start is not None
        and ctx.existing_planned_end is not None
    ):
        pinned_start = as_utc(ctx.existing_planned_start)
        pinned_end = as_utc(ctx.existing_planned_end)
        ready = predecessor_ready_floor(ctx)
        early = ready is not None and pinned_start < ready
        crossed = first_kept_crossing(kept, ctx.order_id, pinned_start, pinned_end) is not None
        return QueuePlacement(
            pinned_start,
            pinned_end,
            cursor,
            overlap=crossed,
            before_predecessor=early,
            reason=PlacementReason(kind="pinned", moment=pinned_start),
        )

    if (
        ctx.predecessor_chain_unknown
        and not ctx.upstream_input_available
        and ctx.position_sequence > 1
    ):
        return QueuePlacement(None, None, cursor, reason=PlacementReason(kind="undated"))

    if is_unplannable_for_missing_material(ctx):
        return QueuePlacement(None, None, cursor, reason=PlacementReason(kind="undated"))

    not_before, _predecessor_ready_at, earliest_start_date = earliest_start_days(ctx)
    earliest = day_start(earliest_start_date, ctx.zone) if earliest_start_date else as_utc(now)
    if ctx.predecessor_ready_moment is not None:
        earliest = max(earliest, as_utc(ctx.predecessor_ready_moment))
    now_floors = ctx.status == ProductionOrderStatus.QUEUED or earliest_start_date is None
    if ctx.status == ProductionOrderStatus.QUEUED:
        earliest = max(earliest, as_utc(now))
    floor = max(as_utc(cursor), earliest) if cursor is not None else earliest
    # The kept window the order was moved behind, if any.
    behind: KeptWindow | None = None
    try:
        planned_start, planned_end = place(floor, ctx.estimated_duration_minutes, calendar)
        # Each move starts after a kept window's end, so the floor only
        # grows and the loop ends after at most one move per window.
        while crossing := first_kept_crossing(kept, ctx.order_id, planned_start, planned_end):
            behind = crossing
            planned_start, planned_end = place(
                crossing.end, ctx.estimated_duration_minutes, calendar
            )
    except NoWorkingTimeError:
        return QueuePlacement(
            None, None, cursor, no_working_time=True, reason=PlacementReason(kind="undated")
        )
    if behind is not None:
        reason = behind_kept_reason(behind)
    else:
        reason = queued_reason(
            ctx,
            cursor,
            earliest_start_date,
            not_before,
            as_day(ctx.material_ready_at, ctx.zone),
            now if now_floors else None,
        )
    return QueuePlacement(planned_start, planned_end, planned_end, reason=reason)


def keeps_its_dates(ctx: OrderSchedulingContext) -> bool:
    """Whether place_on_queue dates the order without reading its chain: it
    is paused, running, or pinned with a window to keep."""
    if ctx.status == ProductionOrderStatus.PAUSED:
        return True
    if ctx.status == ProductionOrderStatus.IN_PROGRESS and running_since_moment(ctx) is not None:
        return True
    return (
        ctx.pinned
        and ctx.existing_planned_start is not None
        and ctx.existing_planned_end is not None
    )


def machine_kept_windows(
    contexts: Iterable[OrderSchedulingContext], calendar: MachineCalendar, now: datetime
) -> list[KeptWindow]:
    """The windows the running and pinned orders among one machine's
    `contexts` keep on it."""
    windows = (
        kept_window_of(ctx.order_id, place_on_queue(ctx, None, calendar, now))
        for ctx in contexts
        if keeps_its_dates(ctx)
    )
    return [window for window in windows if window is not None]


def first_kept_crossing(
    kept: Sequence[KeptWindow], order_id: int, start: datetime, end: datetime
) -> KeptWindow | None:
    """The earliest kept window of another order that the window from
    `start` to `end` crosses. A window without length crosses a kept window
    it lies inside."""
    crossing = [
        window for window in kept if window.order_id != order_id and _crosses(window, start, end)
    ]
    return min(crossing, key=lambda w: (w.start, w.order_id), default=None)


def behind_kept_reason(window: KeptWindow) -> PlacementReason:
    """The reason of an order moved behind a kept window: it waits on that
    order as on the one before it in its queue."""
    return PlacementReason(kind="queue", moment=window.end, previous_order_id=window.order_id)


def kept_window_of(order_id: int, placement: QueuePlacement) -> KeptWindow | None:
    """The window a kept order holds on its machine, or None when it has no
    dates, as a paused order has none."""
    if placement.planned_start is None or placement.planned_end is None:
        return None
    return KeptWindow(order_id, placement.planned_start, placement.planned_end)


def _crosses(window: KeptWindow, start: datetime, end: datetime) -> bool:
    if start == end:
        return window.start <= start < window.end
    return window.start < end and window.end > start


def running_window(
    ctx: OrderSchedulingContext, running_since: datetime, calendar: MachineCalendar, now: datetime
) -> tuple[datetime, datetime, bool]:
    """A running order's window on its calendar: from its latest start or
    resume to the later of its original end and the end its progress
    forecasts, so an order that overruns pushes the steps after it.

    The original end is the start plus the estimate, or after a resume with
    pieces already processed by then, the resume plus the pieces left at
    the resume, so a pause does not count the whole estimate again. With pieces processed the
    forecast is now plus the pieces left, without setup, since the machine
    is set up already. Without any processed, or without minutes per piece,
    the progress is unknown and the forecast is now, so an order that
    reports only at its end is not pushed while it is on time. The flag says
    whether the forecast stretched the end past the original one."""
    left = max(ctx.quantity - ctx.pieces_processed, 0.0)
    progress = ctx.pieces_processed > 0 and ctx.minutes_per_piece > 0
    left_minutes = round(left * ctx.minutes_per_piece) if progress else 0
    if (
        ctx.last_resumed_at is not None
        and ctx.pieces_processed_at_resume > 0
        and ctx.minutes_per_piece > 0
    ):
        left_at_resume = max(ctx.quantity - ctx.pieces_processed_at_resume, 0.0)
        planned_start, original_end = place(
            running_since, round(left_at_resume * ctx.minutes_per_piece), calendar
        )
    else:
        planned_start, original_end = place(running_since, ctx.estimated_duration_minutes, calendar)
    _forecast_start, forecast_end = place(now, left_minutes, calendar)
    return planned_start, max(original_end, forecast_end), forecast_end > original_end


def predecessor_ready_floor(ctx: OrderSchedulingContext) -> datetime | None:
    """The moment the previous step's pieces are ready, the same floor a
    queued order is placed at: the predecessor's planned end, or the start
    of its ready day, at the tenant's local midnight, when only a day is
    known."""
    if ctx.predecessor_ready_moment is not None:
        return as_utc(ctx.predecessor_ready_moment)
    if ctx.predecessor_ready_at is not None:
        return day_start(ctx.predecessor_ready_at, ctx.zone)
    return None


def placement_conflicts(placement: QueuePlacement) -> list[str]:
    conflicts: list[str] = []
    if placement.no_working_time:
        conflicts.append(ScheduleConflictReason.NO_WORKING_TIME.value)
    if placement.overlap:
        conflicts.append(ScheduleConflictReason.WINDOW_OVERLAP.value)
    if placement.before_predecessor:
        conflicts.append(ScheduleConflictReason.WINDOW_BEFORE_PREDECESSOR.value)
    return conflicts


def schedule_unassigned_orders(orders: list[OrderSchedulingContext]) -> list[ScheduledOrder]:
    """Orders without a machine get no dates and are flagged
    NO_MACHINE_ASSIGNED, except pool-assigned ones (for example a pool
    emptied since assignment), which reflect a deliberate planner decision,
    and manual ones, which never need a machine. The same rule decides the
    conflict on every read path, see compute_conflicts_for_orders."""
    results = []
    for ctx in orders:
        conflicts = static_order_conflicts(ctx)
        if ctx.machine_pool_id is None and not ctx.is_manual_step:
            conflicts.append(ScheduleConflictReason.NO_MACHINE_ASSIGNED.value)
        results.append(ScheduledOrder(ctx.order_id, None, None, conflicts))
    return results


def best_member_placement(
    ctx: OrderSchedulingContext,
    member_calendars: dict[int, MachineCalendar],
    cursors: dict[int, datetime | None],
    now: datetime,
    kept: Mapping[int, Sequence[KeptWindow]] | None = None,
) -> tuple[int | None, QueuePlacement | None]:
    """Trials ctx on every pool member and returns the one that finishes
    earliest with its placement, or None for an empty pool. Calendar-
    independent results tie and the first member wins, which is harmless
    because they consume no capacity. An undated placement says no working
    time only when no member has any for the order."""
    best_member_id: int | None = None
    best: QueuePlacement | None = None
    every_member_idle = True

    for member_id, calendar in member_calendars.items():
        placement = place_on_queue(
            ctx, cursors[member_id], calendar, now, (kept or {}).get(member_id, ())
        )
        every_member_idle = every_member_idle and placement.no_working_time
        if best is None or (
            placement.planned_end is not None
            and (best.planned_end is None or placement.planned_end < best.planned_end)
        ):
            best_member_id, best = member_id, placement

    if best is not None and best.planned_end is None:
        best = replace(best, no_working_time=every_member_idle)
    return best_member_id, best


# (ctx, winning_member_id, placement) for one pool's queue head in a
# pool merge, as the engine trials them.
PoolTrial = tuple[OrderSchedulingContext, int, QueuePlacement]


def pool_finish_order(pool_id: int, trial: PoolTrial) -> tuple[datetime, int, int]:
    """The merge's order of dated trials: earliest finish, then pool id,
    then member id."""
    _ctx, member_id, placement = trial
    assert placement.planned_end is not None
    return placement.planned_end, pool_id, member_id
