"""The rules the forward walk places one order with, shared by the walk and
the constructive engine (engine/repair.py), so both date an order the same
way from the same inputs.

place_on_queue places one order against a known cursor. The queue walks
(walk_machine_queue, walk_manual_orders) and the pool merge
(seed_pool_walk_state, merge_pool_queues) are the walk's own loops over it;
the conflict helpers turn a placement and an order's context into the flags
the board shows. Every day compared here is a day of the tenant's timezone,
which each context carries as `zone`.
"""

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
class QueuePlacement:
    """One order placed on its queue: the window, the cursor for the next
    order, and why the placement is flagged. `no_working_time` says the
    calendar holds no working time for the order; `overlap` says a pinned
    or frozen window starts before the previous order ends, and
    `before_predecessor` that it starts before its predecessor is ready."""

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
) -> QueuePlacement:
    """Places one order against an already-known cursor.

    PAUSED orders consume no capacity. A running order anchors at its
    latest start or resume, which may lie in the past, and ends no earlier
    than its progress forecasts (running_window), and a pinned or
    frozen order keeps its window, and so does a running order its anchor;
    neither moves the cursor backwards, and one that starts before the
    cursor is flagged as an overlap. An order whose predecessor chain is unknown (with nothing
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
        (ctx.pinned or ctx.frozen)
        and ctx.existing_planned_start is not None
        and ctx.existing_planned_end is not None
    ):
        pinned_start = as_utc(ctx.existing_planned_start)
        pinned_end = as_utc(ctx.existing_planned_end)
        ready = predecessor_ready_floor(ctx)
        early = ready is not None and pinned_start < ready
        kept = PlacementReason(kind="pinned" if ctx.pinned else "frozen", moment=pinned_start)
        if cursor is None:
            return QueuePlacement(
                pinned_start, pinned_end, pinned_end, before_predecessor=early, reason=kept
            )
        cursor = as_utc(cursor)
        return QueuePlacement(
            pinned_start,
            pinned_end,
            max(cursor, pinned_end),
            overlap=pinned_start < cursor,
            before_predecessor=early,
            reason=kept,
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
    try:
        planned_start, planned_end = place(floor, ctx.estimated_duration_minutes, calendar)
    except NoWorkingTimeError:
        return QueuePlacement(
            None, None, cursor, no_working_time=True, reason=PlacementReason(kind="undated")
        )
    reason = queued_reason(
        ctx,
        cursor,
        earliest_start_date,
        not_before,
        as_day(ctx.material_ready_at, ctx.zone),
        now if now_floors else None,
    )
    return QueuePlacement(planned_start, planned_end, planned_end, reason=reason)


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


def walk_machine_queue(
    orders: list[OrderSchedulingContext],
    calendar: MachineCalendar,
    now: datetime,
) -> tuple[list[ScheduledOrder], datetime | None, int | None]:
    """Walks one machine's non-terminal orders and returns the placements
    plus the final cursor and the order whose end it is. Running orders come first, since the machine is
    busy with them now wherever they sit in the queue (a pool start appends
    the started order, and an operator may start one that is not at the
    head); the others follow in queue order. order_id breaks ties, so the
    walk never depends on fetch order."""
    results: list[ScheduledOrder] = []
    cursor: datetime | None = None

    # The order whose end the cursor is, named by a placement it holds back.
    cursor_order_id: int | None = None
    for ctx in sorted(
        orders, key=lambda o: (not is_running_order(o), o.queue_sequence, o.order_id)
    ):
        static_conflicts = static_order_conflicts(ctx)
        placement = place_on_queue(ctx, cursor, calendar, now)
        reason = placement.reason
        if reason is not None and reason.kind == "queue":
            reason = replace(reason, previous_order_id=cursor_order_id)
        if placement.next_cursor != cursor:
            cursor_order_id = ctx.order_id
        cursor = placement.next_cursor
        conflicts = with_waiting_and_target_flags(static_conflicts, ctx, placement.planned_end, now)
        conflicts += placement_conflicts(placement)
        results.append(
            ScheduledOrder(
                ctx.order_id,
                placement.planned_start,
                placement.planned_end,
                conflicts,
                reason=reason,
            )
        )

    return results, cursor, cursor_order_id


def walk_manual_orders(
    orders: list[OrderSchedulingContext],
    calendar: MachineCalendar,
    now: datetime,
) -> list[ScheduledOrder]:
    """Places every manual order without a machine on its own against the
    admin default calendar. There is no shared cursor, so one order never
    waits for another and queue_sequence changes no date: each starts at
    the latest of its earliest start, its predecessor's ready moment and
    now. Running, pinned and frozen orders keep their anchor or window as
    on a machine queue, without an overlap to flag."""
    results: list[ScheduledOrder] = []
    for ctx in sorted(orders, key=lambda o: o.order_id):
        placement = place_on_queue(ctx, None, calendar, now)
        conflicts = with_waiting_and_target_flags(
            static_order_conflicts(ctx), ctx, placement.planned_end, now
        )
        conflicts += placement_conflicts(placement)
        results.append(
            ScheduledOrder(
                ctx.order_id,
                placement.planned_start,
                placement.planned_end,
                conflicts,
                reason=placement.reason,
            )
        )
    return results


def schedule_unassigned_orders(orders: list[OrderSchedulingContext]) -> list[ScheduledOrder]:
    """Orders without a machine get no dates and are flagged
    NO_MACHINE_ASSIGNED, except pool-assigned ones (for example a pool
    emptied since assignment), which reflect a deliberate planner decision."""
    results = []
    for ctx in orders:
        conflicts = static_order_conflicts(ctx)
        if ctx.machine_pool_id is None:
            conflicts.append(ScheduleConflictReason.NO_MACHINE_ASSIGNED.value)
        results.append(ScheduledOrder(ctx.order_id, None, None, conflicts))
    return results


def best_member_placement(
    ctx: OrderSchedulingContext,
    member_calendars: dict[int, MachineCalendar],
    cursors: dict[int, datetime | None],
    now: datetime,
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
        placement = place_on_queue(ctx, cursors[member_id], calendar, now)
        every_member_idle = every_member_idle and placement.no_working_time
        if best is None or (
            placement.planned_end is not None
            and (best.planned_end is None or placement.planned_end < best.planned_end)
        ):
            best_member_id, best = member_id, placement

    if best is not None and best.planned_end is None:
        best = replace(best, no_working_time=every_member_idle)
    return best_member_id, best


# (ctx, winning_member_id, placement) for one pool's queue head in
# schedule_all's merge.
PoolTrial = tuple[OrderSchedulingContext, int, QueuePlacement]


def seed_pool_walk_state(
    pool_queues: dict[int, list[OrderSchedulingContext]],
    pool_members: dict[int, list[int]],
    machine_calendars: dict[int, MachineCalendar],
) -> tuple[
    dict[int, list[ScheduledOrder]],
    dict[int, dict[int, MachineCalendar]],
    dict[int, list[OrderSchedulingContext]],
    dict[int, int],
]:
    """Seeds the state merge_pool_queues consumes. A pool with no member
    that has a calendar is resolved immediately as unassigned."""
    by_pool: dict[int, list[ScheduledOrder]] = {}
    pool_member_calendars: dict[int, dict[int, MachineCalendar]] = {}
    pool_sorted_orders: dict[int, list[OrderSchedulingContext]] = {}
    pool_heads: dict[int, int] = {}

    for pool_id, orders in pool_queues.items():
        members = [mid for mid in pool_members.get(pool_id, []) if mid in machine_calendars]
        if not members:
            by_pool[pool_id] = schedule_unassigned_orders(orders)
            continue
        by_pool[pool_id] = []
        pool_member_calendars[pool_id] = {mid: machine_calendars[mid] for mid in members}
        pool_sorted_orders[pool_id] = sorted(orders, key=lambda o: (o.queue_sequence, o.order_id))
        pool_heads[pool_id] = 0

    return by_pool, pool_member_calendars, pool_sorted_orders, pool_heads


def merge_pool_queues(
    by_pool: dict[int, list[ScheduledOrder]],
    pool_member_calendars: dict[int, dict[int, MachineCalendar]],
    pool_sorted_orders: dict[int, list[OrderSchedulingContext]],
    pool_heads: dict[int, int],
    machine_cursors: dict[int, datetime | None],
    cursor_order_ids: dict[int, int | None],
    now: datetime,
) -> None:
    """Earliest-finish merge of the pool queues (see schedule_all),
    mutating by_pool, machine_cursors, cursor_order_ids and pool_heads in
    place. A placement the member's cursor holds back names the order whose
    end that cursor is. The winning
    member is reported only as trial_machine_id and the order's machine_id
    stays unset, because the concrete machine is chosen later by Auto-Plan
    or the shop-floor Start dialog."""

    def _remaining_pool_ids() -> list[int]:
        return [pid for pid in pool_sorted_orders if pool_heads[pid] < len(pool_sorted_orders[pid])]

    while _remaining_pool_ids():
        trials: dict[int, PoolTrial] = {}
        for pool_id in _remaining_pool_ids():
            ctx = pool_sorted_orders[pool_id][pool_heads[pool_id]]
            member_id, placement = best_member_placement(
                ctx, pool_member_calendars[pool_id], machine_cursors, now
            )
            assert member_id is not None and placement is not None
            trials[pool_id] = (ctx, member_id, placement)

        dateless_pool_ids = [
            pid for pid, (_, _, placement) in trials.items() if placement.planned_end is None
        ]
        if dateless_pool_ids:
            for pool_id in dateless_pool_ids:
                ctx, _member_id, placement = trials[pool_id]
                static_conflicts = static_order_conflicts(ctx)
                conflicts = with_waiting_and_target_flags(static_conflicts, ctx, None, now)
                conflicts += placement_conflicts(placement)
                by_pool[pool_id].append(ScheduledOrder(ctx.order_id, None, None, conflicts, None))
                pool_heads[pool_id] += 1
            continue

        best_pool_id = min(trials, key=lambda pid: pool_finish_order(pid, trials[pid]))
        ctx, member_id, placement = trials[best_pool_id]
        static_conflicts = static_order_conflicts(ctx)
        conflicts = with_waiting_and_target_flags(static_conflicts, ctx, placement.planned_end, now)
        conflicts += placement_conflicts(placement)
        reason = placement.reason
        if reason is not None and reason.kind == "queue":
            reason = replace(reason, previous_order_id=cursor_order_ids.get(member_id))
        by_pool[best_pool_id].append(
            ScheduledOrder(
                ctx.order_id,
                placement.planned_start,
                placement.planned_end,
                conflicts,
                member_id,
                reason=reason,
            )
        )
        if placement.next_cursor != machine_cursors.get(member_id):
            cursor_order_ids[member_id] = ctx.order_id
        machine_cursors[member_id] = placement.next_cursor
        pool_heads[best_pool_id] += 1


def pool_finish_order(pool_id: int, trial: PoolTrial) -> tuple[datetime, int, int]:
    """The merge's order of dated trials: earliest finish, then pool id,
    then member id."""
    _ctx, member_id, placement = trial
    assert placement.planned_end is not None
    return placement.planned_end, pool_id, member_id
