"""The forward walk that dates every production order on its queue.

The walk places each machine's orders in queue_sequence order, each
starting at max(previous planned_end, earliest_start), never before now for
a queued order, and snapped into working windows. A manual order without a
machine shares no queue: it is placed on its own against the admin default
calendar, so manual orders take no capacity from each other. Running orders anchor at
their latest start, and pinned and frozen orders keep their window without
moving the cursor backwards; a kept window that overlaps the order before it
is flagged. A machine whose calendar holds no working time leaves its own
queue undated and flagged, and every other queue is walked as usual.
earliest_start folds in not_before, the lot's predecessor chain readiness
and, for sequence 1, raw-material readiness. An order whose predecessor
chain has an undated open position, or whose sequence-1 raw material has
neither arrived nor a forecast, stays undated rather than being floored at
a meaningless cursor, unless parts are already waiting at its step. Every
day the walk floors at or compares with is a day of the tenant's timezone,
which each context carries as `zone`: an earliest start day begins at local
midnight, and a planned end counts on its local day against the target date.

One schedule_all pass reads predecessor readiness from data fixed before
the walk, so a chain of dependent positions can lag behind.
schedule_all_propagated repeats the pass, refreshing readiness from the
previous pass's placed ends, until nothing changes. Each pass settles at
least one more link of every chain, so an acyclic set of chains settles
within one pass per position plus the pass that finds nothing changed;
that count is the pass limit. Orders still changing at the limit wait on
a cycle, such as a successor queued ahead of its own predecessor on one
machine, which no number of passes resolves; the result names them in
unsettled_order_ids.

explain_earliest_start reuses the walk's own branches so the explanation
shown to users can never disagree with the placement.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from dataclasses import field
from dataclasses import replace
from datetime import date
from datetime import datetime
from datetime import tzinfo
from typing import Literal

from src.modules.fulfillment.domain.policies.wait_after import ready_after_wait
from src.modules.fulfillment.domain.services.scheduling._shared import day_of
from src.modules.fulfillment.domain.services.scheduling.chain_cycles import cycle_blocked_order_ids
from src.modules.fulfillment.domain.services.scheduling.earliest_start import (
    resolve_internal_predecessor_ready_at,
)
from src.modules.fulfillment.domain.services.scheduling.machine_calendar import MachineCalendar
from src.modules.fulfillment.domain.services.scheduling.walk_context import ExternalForecast
from src.modules.fulfillment.domain.services.scheduling.walk_context import OrderSchedulingContext
from src.modules.fulfillment.domain.services.scheduling.walk_context import ScheduledOrder
from src.modules.fulfillment.domain.services.scheduling.walk_context import (
    refresh_predecessor_readiness,
)
from src.modules.fulfillment.domain.services.scheduling.walk_context import (
    resolve_external_forecasts,
)
from src.modules.fulfillment.domain.services.scheduling.walk_rules import (
    QueuePlacement as QueuePlacement,
)
from src.modules.fulfillment.domain.services.scheduling.walk_rules import earliest_start_days
from src.modules.fulfillment.domain.services.scheduling.walk_rules import (
    is_unplannable_for_missing_material as is_unplannable_for_missing_material,
)
from src.modules.fulfillment.domain.services.scheduling.walk_rules import merge_pool_queues
from src.modules.fulfillment.domain.services.scheduling.walk_rules import (
    place_on_queue as place_on_queue,
)
from src.modules.fulfillment.domain.services.scheduling.walk_rules import running_since_moment
from src.modules.fulfillment.domain.services.scheduling.walk_rules import (
    schedule_unassigned_orders as schedule_unassigned_orders,
)
from src.modules.fulfillment.domain.services.scheduling.walk_rules import seed_pool_walk_state
from src.modules.fulfillment.domain.services.scheduling.walk_rules import static_order_conflicts
from src.modules.fulfillment.domain.services.scheduling.walk_rules import walk_machine_queue
from src.modules.fulfillment.domain.services.scheduling.walk_rules import walk_manual_orders
from src.modules.fulfillment.domain.services.scheduling.walk_rules import (
    with_waiting_and_target_flags,
)
from src.modules.fulfillment.domain.value_objects.schedule_conflict import ScheduleConflictReason
from src.shared_kernel.domain.services.clock import as_utc


def compute_order_conflicts(
    ctx: OrderSchedulingContext, planned_end: datetime | None, now: datetime
) -> list[str]:
    """Conflict flags from an order's persisted state without a calendar
    walk, for the plain production-order read model. Never includes
    NO_MACHINE_ASSIGNED; callers add that based on machine_id."""
    return with_waiting_and_target_flags(static_order_conflicts(ctx), ctx, planned_end, now)


EarliestStartReason = Literal[
    "in_progress",
    "pinned",
    "frozen",
    "not_before",
    "predecessor",
    "material",
    "queue",
    "unknown_chain",
    "missing_material",
    "none",
]


@dataclass(frozen=True)
class EarliestStartExplanation:
    """What currently governs one order's earliest possible start, derived
    on read. `date` is None for unknown_chain, missing_material and none."""

    reason: EarliestStartReason
    date: date | None


def explain_earliest_start(
    ctx: OrderSchedulingContext, *, on_queue: bool = True
) -> EarliestStartExplanation:
    """Names the advance_machine_queue branch that governs ctx's earliest
    start, so a read model can never disagree with the forward walk.

    The reason is the latest of not_before, predecessor and material
    readiness, except that `queue` is reported when the persisted
    planned_start lies later than that date, because the machine queue
    pushed the start out. The date reported then stays the constraint's.
    A manual order without a machine waits behind no other order, so the
    caller passes `on_queue=False` for it and `queue` is never reported.
    Every date is a day of the tenant's timezone."""
    running_since = running_since_moment(ctx)
    if running_since is not None:
        return EarliestStartExplanation("in_progress", day_of(running_since, ctx.zone))
    if (
        (ctx.pinned or ctx.frozen)
        and ctx.existing_planned_start is not None
        and ctx.existing_planned_end is not None
    ):
        return EarliestStartExplanation(
            "pinned" if ctx.pinned else "frozen", day_of(ctx.existing_planned_start, ctx.zone)
        )
    if (
        ctx.predecessor_chain_unknown
        and not ctx.upstream_input_available
        and ctx.position_sequence > 1
    ):
        return EarliestStartExplanation("unknown_chain", None)
    if is_unplannable_for_missing_material(ctx):
        return EarliestStartExplanation("missing_material", None)

    not_before, predecessor_ready_at, earliest_start_date = earliest_start_days(ctx)
    if earliest_start_date is None:
        return EarliestStartExplanation("none", None)
    if (
        on_queue
        and ctx.existing_planned_start is not None
        and day_of(ctx.existing_planned_start, ctx.zone) > earliest_start_date
    ):
        return EarliestStartExplanation("queue", earliest_start_date)
    if not_before == earliest_start_date:
        return EarliestStartExplanation("not_before", earliest_start_date)
    if predecessor_ready_at == earliest_start_date:
        return EarliestStartExplanation("predecessor", earliest_start_date)
    return EarliestStartExplanation("material", earliest_start_date)


def advance_machine_queue(
    ctx: OrderSchedulingContext,
    cursor: datetime | None,
    calendar: MachineCalendar,
    now: datetime,
) -> tuple[datetime | None, datetime | None, datetime | None]:
    """Places one order against an already-known cursor and returns
    (planned_start, planned_end, next_cursor), see place_on_queue. Auto-Plan
    appends to queues only, so the cursor is the same for every trial at a
    given point and trials need not re-walk the queue."""
    placement = place_on_queue(ctx, cursor, calendar, now)
    return placement.planned_start, placement.planned_end, placement.next_cursor


@dataclass(frozen=True)
class ScheduleWalkResult:
    """The output of one schedule_all walk. machine_cursors holds each
    machine's last committed planned_end, including pool orders that
    floated onto it."""

    by_machine: dict[int, list[ScheduledOrder]]
    by_pool: dict[int, list[ScheduledOrder]]
    manual: list[ScheduledOrder]
    unassigned: list[ScheduledOrder]
    machine_cursors: dict[int, datetime | None]
    # Keyed by lot_position_id; only schedule_all_propagated fills it.
    external_forecasts: dict[int, ExternalForecast] = field(default_factory=dict)
    # The orders whose readiness still changed at schedule_all_propagated's
    # pass limit, empty once the walk settled (module docstring).
    unsettled_order_ids: frozenset[int] = frozenset()

    def all_orders(self) -> list[ScheduledOrder]:
        """Every placement of the walk, flattened in no meaningful order."""
        result: list[ScheduledOrder] = []
        for orders in self.by_machine.values():
            result.extend(orders)
        for orders in self.by_pool.values():
            result.extend(orders)
        result.extend(self.manual)
        result.extend(self.unassigned)
        return result


def schedule_all(
    machine_queues: dict[int, list[OrderSchedulingContext]],
    machine_calendars: dict[int, MachineCalendar],
    pool_queues: dict[int, list[OrderSchedulingContext]],
    pool_members: dict[int, list[int]],
    manual_queue: list[OrderSchedulingContext],
    manual_calendar: MachineCalendar,
    unassigned: list[OrderSchedulingContext],
    now: datetime,
) -> ScheduleWalkResult:
    """The unified forward walk over machine, pool, manual and unassigned
    queues. All of them share one machine_cursors map, so a pool order can
    never land on a member's own commitments and two pools sharing a member
    can never double-book it.

    Machine-assigned queues are walked first and win outright. Pools are
    then merged as an earliest-finish merge of FIFO queues: each round
    trials every pool's head, commits all undated heads at once (so one
    undated head cannot stall another pool), and otherwise commits only the
    single earliest finish, ties broken by pool id then member id. Each
    manual order is placed on its own against the admin default calendar
    (walk_manual_orders), and unassigned orders get no dates.
    """
    _assert_machine_queues_have_calendars(machine_queues, machine_calendars)
    by_machine, machine_cursors, cursor_order_ids = _walk_all_machine_queues(
        machine_queues, machine_calendars, now
    )
    by_pool, pool_member_calendars, pool_sorted_orders, pool_heads = seed_pool_walk_state(
        pool_queues, pool_members, machine_calendars
    )
    merge_pool_queues(
        by_pool,
        pool_member_calendars,
        pool_sorted_orders,
        pool_heads,
        machine_cursors,
        cursor_order_ids,
        now,
    )

    manual = walk_manual_orders(manual_queue, manual_calendar, now)
    unassigned_results = schedule_unassigned_orders(unassigned)

    return ScheduleWalkResult(
        by_machine=by_machine,
        by_pool=by_pool,
        manual=manual,
        unassigned=unassigned_results,
        machine_cursors=machine_cursors,
    )


def _assert_machine_queues_have_calendars(
    machine_queues: dict[int, list[OrderSchedulingContext]],
    machine_calendars: dict[int, MachineCalendar],
) -> None:
    """A queue without a calendar is a caller bug; raising beats silently
    dropping the queue."""
    for machine_id in machine_queues:
        if machine_id not in machine_calendars:
            raise ValueError(f"machine {machine_id} has orders queued but no calendar")


def _walk_all_machine_queues(
    machine_queues: dict[int, list[OrderSchedulingContext]],
    machine_calendars: dict[int, MachineCalendar],
    now: datetime,
) -> tuple[dict[int, list[ScheduledOrder]], dict[int, datetime | None], dict[int, int | None]]:
    """Walks every machine queue. Every machine with a calendar gets a
    cursor entry, even with an empty queue, so the pool merge can seed
    from it, and the order whose end the cursor is, so a pool order held
    by it can name it."""
    by_machine: dict[int, list[ScheduledOrder]] = {}
    machine_cursors: dict[int, datetime | None] = {}
    cursor_order_ids: dict[int, int | None] = {}
    for machine_id in sorted(machine_calendars):
        results, cursor, cursor_order_id = walk_machine_queue(
            machine_queues.get(machine_id, []), machine_calendars[machine_id], now
        )
        by_machine[machine_id] = results
        machine_cursors[machine_id] = cursor
        cursor_order_ids[machine_id] = cursor_order_id
    return by_machine, machine_cursors, cursor_order_ids


def placed_ends_by_position(
    contexts: Iterable[OrderSchedulingContext], result: ScheduleWalkResult
) -> dict[int, date | None]:
    """Each position's in-run ready date from one pass, the tenant day of
    its latest planned end plus the wait after the position. A position
    whose orders are all undated maps to None rather than being absent, and
    callers must tell the two apart (see position_ready_at_in_run)."""
    scheduled_by_id = {s.order_id: s for s in result.all_orders()}
    ends_by_position: dict[int, list[datetime | None]] = {}
    zone_by_position: dict[int, tzinfo] = {}
    for ctx in contexts:
        if ctx.lot_position_id is None:
            continue
        scheduled = scheduled_by_id.get(ctx.order_id)
        planned_end = scheduled.planned_end if scheduled is not None else None
        ready = (
            ready_after_wait(planned_end, ctx.wait_after_minutes)
            if planned_end is not None
            else None
        )
        ends_by_position.setdefault(ctx.lot_position_id, []).append(ready)
        zone_by_position[ctx.lot_position_id] = ctx.zone
    return {
        position_id: resolve_internal_predecessor_ready_at(ends, zone=zone_by_position[position_id])
        for position_id, ends in ends_by_position.items()
    }


def placed_end_moments_by_position(
    contexts: Iterable[OrderSchedulingContext], result: ScheduleWalkResult
) -> dict[int, datetime | None]:
    """Each position's latest planned end in one pass as a moment, plus the
    wait after the position, the floor of its successors
    (predecessor_ready_moment). A position whose orders are all undated maps
    to None, as in placed_ends_by_position."""
    scheduled_by_id = {s.order_id: s for s in result.all_orders()}
    ends: dict[int, datetime | None] = {}
    for ctx in contexts:
        if ctx.lot_position_id is None:
            continue
        scheduled = scheduled_by_id.get(ctx.order_id)
        end = (
            ready_after_wait(scheduled.planned_end, ctx.wait_after_minutes)
            if scheduled is not None and scheduled.planned_end is not None
            else None
        )
        known = ends.get(ctx.lot_position_id)
        if end is not None:
            ends[ctx.lot_position_id] = max(known, as_utc(end)) if known else as_utc(end)
        else:
            ends.setdefault(ctx.lot_position_id, known)
    return ends


def _all_propagated_contexts(
    machine_queues: dict[int, list[OrderSchedulingContext]],
    pool_queues: dict[int, list[OrderSchedulingContext]],
    manual_queue: list[OrderSchedulingContext],
    unassigned: list[OrderSchedulingContext],
) -> list[OrderSchedulingContext]:
    contexts: list[OrderSchedulingContext] = []
    for queue in machine_queues.values():
        contexts.extend(queue)
    for queue in pool_queues.values():
        contexts.extend(queue)
    contexts.extend(manual_queue)
    contexts.extend(unassigned)
    return contexts


def _refresh_queue(
    queue: list[OrderSchedulingContext],
    placed_end_by_position: dict[int, date | None],
    changed: set[int],
    placed_moment_by_position: dict[int, datetime | None] | None = None,
) -> list[OrderSchedulingContext]:
    """Refreshes every context in one queue and adds to `changed` the order
    of every context whose refreshed fields changed, which is the
    convergence signal."""
    refreshed: list[OrderSchedulingContext] = []
    for ctx in queue:
        new_ctx = refresh_predecessor_readiness(
            ctx, placed_end_by_position, placed_moment_by_position
        )
        if (
            new_ctx.predecessor_ready_at != ctx.predecessor_ready_at
            or new_ctx.predecessor_chain_unknown != ctx.predecessor_chain_unknown
            or new_ctx.stale_external_predecessor != ctx.stale_external_predecessor
            or new_ctx.predecessor_ready_moment != ctx.predecessor_ready_moment
        ):
            changed.add(ctx.order_id)
        refreshed.append(new_ctx)
    return refreshed


def _refresh_grouped_queues(
    queues: dict[int, list[OrderSchedulingContext]],
    placed_end_by_position: dict[int, date | None],
    changed: set[int],
    placed_moment_by_position: dict[int, datetime | None] | None = None,
) -> dict[int, list[OrderSchedulingContext]]:
    return {
        key: _refresh_queue(queue, placed_end_by_position, changed, placed_moment_by_position)
        for key, queue in queues.items()
    }


def _without(
    queues: dict[int, list[OrderSchedulingContext]], blocked: frozenset[int]
) -> dict[int, list[OrderSchedulingContext]]:
    return {
        key: [ctx for ctx in queue if ctx.order_id not in blocked] for key, queue in queues.items()
    }


def _cycle_placements(
    queue: list[OrderSchedulingContext], blocked: frozenset[int]
) -> list[ScheduledOrder]:
    return [
        ScheduledOrder(
            ctx.order_id,
            None,
            None,
            [*static_order_conflicts(ctx), ScheduleConflictReason.CHAIN_CYCLE.value],
        )
        for ctx in queue
        if ctx.order_id in blocked
    ]


def _with_cycle_orders(
    result: ScheduleWalkResult,
    blocked: frozenset[int],
    machine_queues: dict[int, list[OrderSchedulingContext]],
    pool_queues: dict[int, list[OrderSchedulingContext]],
    manual_queue: list[OrderSchedulingContext],
    unassigned: list[OrderSchedulingContext],
) -> ScheduleWalkResult:
    """The result with every cycle-blocked order back in its queue,
    undated, so its stored window is cleared too, in place of the
    placement it got as an order without a queue."""
    by_machine = {key: list(orders) for key, orders in result.by_machine.items()}
    for key, queue in machine_queues.items():
        by_machine.setdefault(key, []).extend(_cycle_placements(queue, blocked))
    by_pool = {key: list(orders) for key, orders in result.by_pool.items()}
    for key, queue in pool_queues.items():
        by_pool.setdefault(key, []).extend(_cycle_placements(queue, blocked))
    return replace(
        result,
        by_machine=by_machine,
        by_pool=by_pool,
        manual=[*result.manual, *_cycle_placements(manual_queue, blocked)],
        unassigned=[
            *(s for s in result.unassigned if s.order_id not in blocked),
            *_cycle_placements(unassigned, blocked),
        ],
    )


def propagation_pass_limit(contexts: Iterable[OrderSchedulingContext]) -> int:
    """One pass per distinct position plus the pass that finds nothing
    changed, the most an acyclic set of chains needs (module docstring)."""
    positions = {ctx.lot_position_id for ctx in contexts if ctx.lot_position_id is not None}
    return len(positions) + 1


def schedule_all_propagated(
    machine_queues: dict[int, list[OrderSchedulingContext]],
    machine_calendars: dict[int, MachineCalendar],
    pool_queues: dict[int, list[OrderSchedulingContext]],
    pool_members: dict[int, list[int]],
    manual_queue: list[OrderSchedulingContext],
    manual_calendar: MachineCalendar,
    unassigned: list[OrderSchedulingContext],
    now: datetime,
    max_passes: int | None = None,
) -> tuple[ScheduleWalkResult, int]:
    """Runs schedule_all until predecessor readiness stops changing, so a
    whole lot chain moves in one recompute. Returns the final result, with
    external forecasts filled and the orders a cycle kept from settling,
    and the number of passes run (at least 1). `max_passes` defaults to
    propagation_pass_limit.

    The orders on a wait cycle, such as a step queued ahead of its own
    predecessor on one machine, are taken out of the walk first
    (chain_cycles.py) and come back undated, flagged `chain_cycle`, so they
    take no capacity and no date runs away. A cycle the graph cannot see,
    one through a pool, whose orders go to whichever member finishes first,
    still keeps its orders moving to the pass limit; with the default limit
    those orders are then walked once more the same way, so their runaway
    dates are never kept. The result still names them in
    `unsettled_order_ids`."""
    args = (
        machine_queues,
        machine_calendars,
        pool_queues,
        pool_members,
        manual_queue,
        manual_calendar,
        unassigned,
        now,
    )
    result, passes = _schedule_all_propagated(*args, max_passes, frozenset())
    if max_passes is not None or not result.unsettled_order_ids:
        return result, passes
    settled, more = _schedule_all_propagated(*args, None, result.unsettled_order_ids)
    return replace(settled, unsettled_order_ids=result.unsettled_order_ids), passes + more


def _schedule_all_propagated(
    machine_queues: dict[int, list[OrderSchedulingContext]],
    machine_calendars: dict[int, MachineCalendar],
    pool_queues: dict[int, list[OrderSchedulingContext]],
    pool_members: dict[int, list[int]],
    manual_queue: list[OrderSchedulingContext],
    manual_calendar: MachineCalendar,
    unassigned: list[OrderSchedulingContext],
    now: datetime,
    max_passes: int | None,
    also_blocked: frozenset[int],
) -> tuple[ScheduleWalkResult, int]:
    every_context = _all_propagated_contexts(machine_queues, pool_queues, manual_queue, unassigned)
    blocked = cycle_blocked_order_ids(machine_queues, every_context) | also_blocked
    if blocked:
        # Walked as orders without a queue, which get no dates, so their
        # positions read as undated and the later steps of their lots wait.
        result, passes = _schedule_all_propagated(
            _without(machine_queues, blocked),
            machine_calendars,
            _without(pool_queues, blocked),
            pool_members,
            [ctx for ctx in manual_queue if ctx.order_id not in blocked],
            manual_calendar,
            [*unassigned, *(ctx for ctx in every_context if ctx.order_id in blocked)],
            now,
            max_passes,
            frozenset(),
        )
        return _with_cycle_orders(
            result, blocked, machine_queues, pool_queues, manual_queue, unassigned
        ), passes
    if max_passes is None:
        max_passes = propagation_pass_limit(
            _all_propagated_contexts(machine_queues, pool_queues, manual_queue, unassigned)
        )
    max_passes = max(max_passes, 1)
    for pass_number in range(1, max_passes + 1):
        result = schedule_all(
            machine_queues,
            machine_calendars,
            pool_queues,
            pool_members,
            manual_queue,
            manual_calendar,
            unassigned,
            now,
        )
        contexts = _all_propagated_contexts(machine_queues, pool_queues, manual_queue, unassigned)
        placed_end_by_position = placed_ends_by_position(contexts, result)
        result = replace(
            result,
            external_forecasts=resolve_external_forecasts(contexts, placed_end_by_position),
        )
        moments = placed_end_moments_by_position(contexts, result)
        changed: set[int] = set()
        machine_queues = _refresh_grouped_queues(
            machine_queues, placed_end_by_position, changed, moments
        )
        pool_queues = _refresh_grouped_queues(pool_queues, placed_end_by_position, changed, moments)
        manual_queue = _refresh_queue(manual_queue, placed_end_by_position, changed, moments)
        unassigned = _refresh_queue(unassigned, placed_end_by_position, changed, moments)

        if not changed:
            return result, pass_number
        if pass_number >= max_passes:
            return replace(result, unsettled_order_ids=frozenset(changed)), pass_number

    raise AssertionError("schedule_all_propagated: loop exited without returning")
