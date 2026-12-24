"""What a dating run returns and the rules read beside it.

ScheduleWalkResult is the engine's result: every order's planned window per
machine, pool, manual and unassigned queue, the machines' cursors and the
external forecasts. advance_machine_queue places one order against a known
cursor, which Auto-Plan's placement trials use. compute_order_conflicts flags
an order from its persisted state, and placed_ends_by_position and
placed_end_moments_by_position read a result back per lot position.
explain_earliest_start reuses the placement rules' own branches, so the
explanation shown to users can never disagree with the placement. Every day
these compare with is a day of the tenant's timezone, which each context
carries as `zone`.
"""

from collections.abc import Iterable
from collections.abc import Sequence
from dataclasses import dataclass
from dataclasses import field
from datetime import date
from datetime import datetime
from datetime import tzinfo
from typing import Literal

from src.modules.fulfillment.domain.policies.wait_after import ready_after_wait
from src.modules.fulfillment.domain.services.scheduling._shared import day_of
from src.modules.fulfillment.domain.services.scheduling.earliest_start import (
    resolve_internal_predecessor_ready_at,
)
from src.modules.fulfillment.domain.services.scheduling.machine_calendar import MachineCalendar
from src.modules.fulfillment.domain.services.scheduling.walk_context import ExternalForecast
from src.modules.fulfillment.domain.services.scheduling.walk_context import OrderSchedulingContext
from src.modules.fulfillment.domain.services.scheduling.walk_context import ScheduledOrder
from src.modules.fulfillment.domain.services.scheduling.walk_rules import KeptWindow
from src.modules.fulfillment.domain.services.scheduling.walk_rules import (
    QueuePlacement as QueuePlacement,
)
from src.modules.fulfillment.domain.services.scheduling.walk_rules import earliest_start_days
from src.modules.fulfillment.domain.services.scheduling.walk_rules import (
    is_unplannable_for_missing_material as is_unplannable_for_missing_material,
)
from src.modules.fulfillment.domain.services.scheduling.walk_rules import (
    place_on_queue as place_on_queue,
)
from src.modules.fulfillment.domain.services.scheduling.walk_rules import running_since_moment
from src.modules.fulfillment.domain.services.scheduling.walk_rules import (
    schedule_unassigned_orders as schedule_unassigned_orders,
)
from src.modules.fulfillment.domain.services.scheduling.walk_rules import static_order_conflicts
from src.modules.fulfillment.domain.services.scheduling.walk_rules import (
    with_waiting_and_target_flags,
)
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
    start, so a read model can never disagree with the placement.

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
        ctx.pinned
        and ctx.existing_planned_start is not None
        and ctx.existing_planned_end is not None
    ):
        return EarliestStartExplanation("pinned", day_of(ctx.existing_planned_start, ctx.zone))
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
    kept: Sequence[KeptWindow] = (),
) -> tuple[datetime | None, datetime | None, datetime | None]:
    """Places one order against an already-known cursor and the machine's
    kept windows and returns (planned_start, planned_end, next_cursor), see
    place_on_queue. Auto-Plan appends to queues only, so the cursor is the
    same for every trial at a given point and trials need not re-walk the
    queue."""
    placement = place_on_queue(ctx, cursor, calendar, now, kept)
    return placement.planned_start, placement.planned_end, placement.next_cursor


@dataclass(frozen=True)
class ScheduleWalkResult:
    """The output of one dating run. machine_cursors holds each machine's
    last committed planned_end, including pool orders that floated onto
    it."""

    by_machine: dict[int, list[ScheduledOrder]]
    by_pool: dict[int, list[ScheduledOrder]]
    manual: list[ScheduledOrder]
    unassigned: list[ScheduledOrder]
    machine_cursors: dict[int, datetime | None]
    # Keyed by lot_position_id.
    external_forecasts: dict[int, ExternalForecast] = field(default_factory=dict)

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
