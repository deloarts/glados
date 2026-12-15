"""Checks a dated schedule against the hard rules, for either scheduler.

The validator reads only the snapshot and the result, never how the result
was made, so it checks the walk and the engine alike. It derives each
order's final readiness from the result itself, the way the walk refreshes
it, and reports every rule an order breaks:

- every order of the snapshot is in the result once, on its own queue;
- a window has both ends or none, and never ends before it starts;
- a paused order holds no window;
- two windows on one machine overlap only where the walk flags the
  overlap, which happens only for a running or kept window;
- an order the scheduler moves is never placed in the past, before its
  not-before day, or before its predecessors' pieces are ready;
- such an order's window is the working time its duration takes on its
  calendar from its start, unless a run with people placed it by its
  phases, which people_rules.py checks phase by phase together with the
  draws.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from src.modules.fulfillment.domain.services.scheduling._shared import day_start
from src.modules.fulfillment.domain.services.scheduling.engine.people import PeopleRecord
from src.modules.fulfillment.domain.services.scheduling.engine.people_rules import PeopleRule
from src.modules.fulfillment.domain.services.scheduling.engine.people_rules import phased_order_ids
from src.modules.fulfillment.domain.services.scheduling.engine.people_rules import validate_people
from src.modules.fulfillment.domain.services.scheduling.engine.repair import keeps_its_dates
from src.modules.fulfillment.domain.services.scheduling.engine.snapshot import EngineSnapshot
from src.modules.fulfillment.domain.services.scheduling.machine_calendar import MachineCalendar
from src.modules.fulfillment.domain.services.scheduling.machine_calendar import place
from src.modules.fulfillment.domain.services.scheduling.schedule_result import ScheduleWalkResult
from src.modules.fulfillment.domain.services.scheduling.schedule_result import (
    placed_end_moments_by_position,
)
from src.modules.fulfillment.domain.services.scheduling.schedule_result import (
    placed_ends_by_position,
)
from src.modules.fulfillment.domain.services.scheduling.walk_context import OrderSchedulingContext
from src.modules.fulfillment.domain.services.scheduling.walk_context import ScheduledOrder
from src.modules.fulfillment.domain.services.scheduling.walk_context import (
    refresh_predecessor_readiness,
)
from src.modules.fulfillment.domain.services.scheduling.walk_rules import predecessor_ready_floor
from src.modules.fulfillment.domain.value_objects.production_status import ProductionOrderStatus
from src.modules.fulfillment.domain.value_objects.schedule_conflict import ScheduleConflictReason
from src.shared_kernel.domain.services.clock import as_utc

ViolationRule = (
    Literal[
        "missing",
        "duplicate",
        "wrong_queue",
        "half_window",
        "ends_before_start",
        "paused_dated",
        "unflagged_overlap",
        "in_the_past",
        "before_not_before",
        "before_predecessor",
        "outside_working_time",
    ]
    | PeopleRule
)


@dataclass(frozen=True)
class PlanViolation:
    order_id: int
    rule: ViolationRule
    # The other order of an overlap.
    other_order_id: int | None = None


def validate_schedule(
    snapshot: EngineSnapshot, result: ScheduleWalkResult, people: PeopleRecord | None = None
) -> list[PlanViolation]:
    """Every hard rule the result breaks, sorted by order id and rule. With
    the record of a run with people, its phases and draws are checked too."""
    violations: list[PlanViolation] = []
    phased = phased_order_ids(people) if people is not None else frozenset()
    placed = _placed_once(snapshot, result, violations)
    contexts = {ctx.order_id: ctx for ctx in snapshot.contexts()}
    final = _final_readiness(snapshot, result)
    for order_id, scheduled in placed.items():
        violations.extend(_window_rules(contexts[order_id], scheduled))
    violations.extend(_overlaps(result))
    for queue_key, calendar, queue in _calendared(snapshot, result):
        for scheduled in queue:
            ctx = final.get(scheduled.order_id)
            if ctx is None or scheduled.planned_start is None or scheduled.planned_end is None:
                continue
            calendar_used = (
                snapshot.machine_calendars.get(scheduled.trial_machine_id, calendar)
                if scheduled.trial_machine_id is not None
                else calendar
            )
            violations.extend(
                _moved_order_rules(
                    ctx,
                    scheduled,
                    calendar_used,
                    snapshot.now,
                    queue_key,
                    phased=scheduled.order_id in phased,
                )
            )
    if people is not None:
        violations.extend(
            PlanViolation(order_id, rule)
            for order_id, rule in validate_people(snapshot, result, people)
        )
    return sorted(violations, key=lambda v: (v.order_id, v.rule, v.other_order_id or 0))


def _placed_once(
    snapshot: EngineSnapshot, result: ScheduleWalkResult, violations: list[PlanViolation]
) -> dict[int, ScheduledOrder]:
    expected: dict[int, tuple[str, int | None]] = {}
    for key, queue in snapshot.machine_queues.items():
        expected.update({ctx.order_id: ("machine", key) for ctx in queue})
    for key, queue in snapshot.pool_queues.items():
        expected.update({ctx.order_id: ("pool", key) for ctx in queue})
    expected.update({ctx.order_id: ("manual", None) for ctx in snapshot.manual_queue})
    expected.update({ctx.order_id: ("unassigned", None) for ctx in snapshot.unassigned})

    placed: dict[int, ScheduledOrder] = {}
    for where, scheduled in _every_placement(result):
        if scheduled.order_id in placed:
            violations.append(PlanViolation(scheduled.order_id, "duplicate"))
            continue
        placed[scheduled.order_id] = scheduled
        if expected.get(scheduled.order_id) != where:
            violations.append(PlanViolation(scheduled.order_id, "wrong_queue"))
    violations.extend(
        PlanViolation(order_id, "missing") for order_id in sorted(set(expected) - set(placed))
    )
    return placed


def _every_placement(
    result: ScheduleWalkResult,
) -> Iterable[tuple[tuple[str, int | None], ScheduledOrder]]:
    for key, orders in result.by_machine.items():
        for scheduled in orders:
            yield ("machine", key), scheduled
    for key, orders in result.by_pool.items():
        for scheduled in orders:
            yield ("pool", key), scheduled
    for scheduled in result.manual:
        yield ("manual", None), scheduled
    for scheduled in result.unassigned:
        yield ("unassigned", None), scheduled


def _window_rules(ctx: OrderSchedulingContext, scheduled: ScheduledOrder) -> list[PlanViolation]:
    start, end = scheduled.planned_start, scheduled.planned_end
    if (start is None) != (end is None):
        return [PlanViolation(ctx.order_id, "half_window")]
    if start is None or end is None:
        return []
    found: list[PlanViolation] = []
    if as_utc(end) < as_utc(start):
        found.append(PlanViolation(ctx.order_id, "ends_before_start"))
    if ctx.status == ProductionOrderStatus.PAUSED:
        found.append(PlanViolation(ctx.order_id, "paused_dated"))
    return found


def _overlaps(result: ScheduleWalkResult) -> list[PlanViolation]:
    """Windows on one machine, the pool orders on the member they landed on
    included, that overlap without the walk's overlap flag on either."""
    found: list[PlanViolation] = []
    for orders in _windows_by_machine(result).values():
        found.extend(_unflagged_overlaps(orders))
    return found


def _windows_by_machine(result: ScheduleWalkResult) -> dict[int, list[ScheduledOrder]]:
    """The windows with length on each machine. A window without length
    occupies nothing."""
    by_machine: dict[int, list[ScheduledOrder]] = {}
    placed = [(key, s) for key, orders in result.by_machine.items() for s in orders]
    placed += [
        (s.trial_machine_id, s)
        for orders in result.by_pool.values()
        for s in orders
        if s.trial_machine_id is not None
    ]
    for key, s in placed:
        if s.planned_start is not None and s.planned_end is not None and _start(s) < _end(s):
            by_machine.setdefault(key, []).append(s)
    return by_machine


def _unflagged_overlaps(orders: list[ScheduledOrder]) -> list[PlanViolation]:
    flagged = ScheduleConflictReason.WINDOW_OVERLAP.value
    windows = sorted(orders, key=lambda s: (_start(s), s.order_id))
    found: list[PlanViolation] = []
    for index, earlier in enumerate(windows):
        for later in windows[index + 1 :]:
            if _start(later) >= _end(earlier):
                break
            if flagged not in earlier.conflicts and flagged not in later.conflicts:
                found.append(PlanViolation(later.order_id, "unflagged_overlap", earlier.order_id))
    return found


def _start(scheduled: ScheduledOrder) -> datetime:
    assert scheduled.planned_start is not None
    return as_utc(scheduled.planned_start)


def _end(scheduled: ScheduledOrder) -> datetime:
    assert scheduled.planned_end is not None
    return as_utc(scheduled.planned_end)


def _final_readiness(
    snapshot: EngineSnapshot, result: ScheduleWalkResult
) -> dict[int, OrderSchedulingContext]:
    contexts = snapshot.contexts()
    days = placed_ends_by_position(contexts, result)
    moments = placed_end_moments_by_position(contexts, result)
    return {ctx.order_id: refresh_predecessor_readiness(ctx, days, moments) for ctx in contexts}


def _calendared(
    snapshot: EngineSnapshot, result: ScheduleWalkResult
) -> Iterable[tuple[str, MachineCalendar, list[ScheduledOrder]]]:
    for key, orders in result.by_machine.items():
        calendar = snapshot.machine_calendars.get(key)
        if calendar is not None:
            yield "machine", calendar, orders
    for orders in result.by_pool.values():
        yield "pool", snapshot.manual_calendar, orders
    yield "manual", snapshot.manual_calendar, result.manual


def _moved_order_rules(
    ctx: OrderSchedulingContext,
    scheduled: ScheduledOrder,
    calendar: MachineCalendar,
    now: datetime,
    queue_key: str,
    *,
    phased: bool = False,
) -> list[PlanViolation]:
    """The rules for an order the scheduler placed from its readiness, which
    only a queued order without a kept window is."""
    if ctx.status != ProductionOrderStatus.QUEUED or keeps_its_dates(ctx):
        return []
    if queue_key == "pool" and scheduled.trial_machine_id is None:
        return []
    start, end = as_utc(_start(scheduled)), as_utc(_end(scheduled))
    found: list[PlanViolation] = []
    if start < as_utc(now):
        found.append(PlanViolation(ctx.order_id, "in_the_past"))
    if ctx.not_before is not None and start < day_start(ctx.not_before, ctx.zone):
        found.append(PlanViolation(ctx.order_id, "before_not_before"))
    ready = predecessor_ready_floor(ctx)
    if ready is not None and start < ready:
        found.append(PlanViolation(ctx.order_id, "before_predecessor"))
    if phased:
        return found
    placed_start, placed_end = place(start, ctx.estimated_duration_minutes, calendar)
    if (as_utc(placed_start), as_utc(placed_end)) != (start, end):
        found.append(PlanViolation(ctx.order_id, "outside_working_time"))
    return found
