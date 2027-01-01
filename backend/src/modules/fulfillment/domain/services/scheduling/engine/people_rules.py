"""The validator's rules on phases and draws, for a run with people.

Like the rest of the validator they read only the snapshot, the result and
the run's record, never how the run made them. An order the run placed by
its phases is checked phase by phase instead of as one block of working
time:

- its phases fill its window, in step order and without overlap;
- an unattended phase, and a phase that draws nobody, is the working time
  its minutes take on its calendar from its start, the unattended hours
  included for the former;
- a phase that draws people works only inside its machine's working time
  and the shift of everyone who works it, adds up to its minutes, and is
  worked at every moment by as many distinct qualified people as its step
  requires.

Across every order, kept windows included, no person draws more on a day
than their bucket holds.
"""

from collections import defaultdict
from datetime import date
from datetime import datetime
from datetime import timedelta
from itertools import pairwise
from typing import Literal

from src.modules.fulfillment.domain.services.scheduling.engine.people import OrderPeople
from src.modules.fulfillment.domain.services.scheduling.engine.people import PeopleRecord
from src.modules.fulfillment.domain.services.scheduling.engine.people import PeopleSource
from src.modules.fulfillment.domain.services.scheduling.engine.people import PlacedPhase
from src.modules.fulfillment.domain.services.scheduling.engine.people import with_unattended_hours
from src.modules.fulfillment.domain.services.scheduling.engine.planning import EnginePlanning
from src.modules.fulfillment.domain.services.scheduling.engine.planning import StepTimes
from src.modules.fulfillment.domain.services.scheduling.engine.snapshot import EngineSnapshot
from src.modules.fulfillment.domain.services.scheduling.machine_calendar import MachineCalendar
from src.modules.fulfillment.domain.services.scheduling.machine_calendar import place
from src.modules.fulfillment.domain.services.scheduling.schedule_result import ScheduleWalkResult
from src.shared_kernel.domain.services.clock import as_utc

# Float minutes and microsecond moments.
_TOLERANCE_MINUTES = 1e-3

PeopleRule = Literal[
    "phase_window",
    "phase_order",
    "phase_minutes",
    "phase_outside_working_time",
    "too_few_people",
    "unqualified_person",
    "beyond_bucket",
]

# An order and the rule it breaks; validator.py turns them into violations.
type Finding = tuple[int, PeopleRule]


def phased_order_ids(record: PeopleRecord) -> frozenset[int]:
    """The orders the run placed by their phases, which the validator checks
    by these rules instead of as one block."""
    return frozenset(order_id for order_id, o in record.orders.items() if not o.kept)


def validate_people(
    snapshot: EngineSnapshot, result: ScheduleWalkResult, record: PeopleRecord
) -> list[Finding]:
    planning = snapshot.planning
    if planning is None:
        return []
    source = PeopleSource(planning)
    found: list[Finding] = []
    windows = {s.order_id: s for s in result.all_orders()}
    for order_id, people in sorted(record.orders.items()):
        if people.kept:
            continue
        scheduled = windows.get(order_id)
        if scheduled is None or scheduled.planned_start is None or scheduled.planned_end is None:
            continue
        calendar = (
            snapshot.machine_calendars.get(people.machine_id)
            if people.machine_id is not None
            else snapshot.manual_calendar
        )
        if calendar is None:
            continue
        unattended = (
            with_unattended_hours(
                calendar, planning.machines[people.machine_id].unattended_weekly_hours
            )
            if people.machine_id is not None and people.machine_id in planning.machines
            else calendar
        )
        found.extend(
            _order_rules(
                people,
                (as_utc(scheduled.planned_start), as_utc(scheduled.planned_end)),
                calendar,
                unattended,
                source,
                planning,
            )
        )
    found.extend(_bucket_rules(record, source))
    return found


def _order_rules(
    people: OrderPeople,
    window: tuple[datetime, datetime],
    calendar: MachineCalendar,
    unattended: MachineCalendar,
    source: PeopleSource,
    planning: EnginePlanning,
) -> list[Finding]:
    order_id = people.order_id
    found: list[Finding] = []
    phases = people.phases
    if phases and (phases[0].start != window[0] or phases[-1].end != window[1]):
        found.append((order_id, "phase_window"))
    for earlier, later in pairwise(phases):
        if later.start < earlier.end or later.spec.step_index < earlier.spec.step_index:
            found.append((order_id, "phase_order"))
            break
    steps = planning.orders[order_id].steps if order_id in planning.orders else ()
    for phase in phases:
        if phase.spec.kind == "unattended" or not phase.spec.draws_people:
            own = unattended if phase.spec.kind == "unattended" else calendar
            if place(phase.start, phase.spec.minutes, own) != (phase.start, phase.end):
                found.append((order_id, "phase_outside_working_time"))
            continue
        step = steps[phase.spec.step_index] if phase.spec.step_index < len(steps) else None
        found.extend(_people_phase_rules(order_id, phase, calendar, source, step))
    return _unique(found)


def _people_phase_rules(
    order_id: int,
    phase: PlacedPhase,
    calendar: MachineCalendar,
    source: PeopleSource,
    step: StepTimes | None,
) -> list[Finding]:
    found: list[Finding] = []
    worked = sum((p.end - p.start).total_seconds() / 60 for p in phase.pieces)
    if abs(worked - phase.spec.minutes) > _TOLERANCE_MINUTES:
        found.append((order_id, "phase_minutes"))
    qualified = set(source.qualified(step)) if step is not None else set()
    for piece in phase.pieces:
        if not _inside(piece.start, piece.end, calendar):
            found.append((order_id, "phase_outside_working_time"))
        if len(set(piece.user_ids)) < phase.spec.persons:
            found.append((order_id, "too_few_people"))
        for user_id in piece.user_ids:
            if user_id not in qualified:
                found.append((order_id, "unqualified_person"))
            if not _on_shift(user_id, piece.start, piece.end, source, calendar):
                found.append((order_id, "phase_outside_working_time"))
    return found


def _inside(start: datetime, end: datetime, calendar: MachineCalendar) -> bool:
    """Whether the stretch lies inside working time without a pause, which
    the calendar may hand out as several windows that touch."""
    reached = start
    for window_start, window_end in calendar.windows_from(start):
        if window_start > reached:
            return False
        reached = window_end
        if end <= reached:
            return True
    return False


def _on_shift(
    user_id: int, start: datetime, end: datetime, source: PeopleSource, calendar: MachineCalendar
) -> bool:
    first = start.astimezone(calendar.zone).date() - timedelta(days=1)
    last = end.astimezone(calendar.zone).date()
    return any(
        shift_start <= start and end <= shift_end
        for shift_start, shift_end, _day in source.shift_windows(user_id, first, last)
    )


def _bucket_rules(record: PeopleRecord, source: PeopleSource) -> list[Finding]:
    drawn: dict[tuple[int, date], float] = defaultdict(float)
    drawers: dict[tuple[int, date], set[int]] = defaultdict(set)
    for order_id, people in record.orders.items():
        for draw in people.draws:
            drawn[(draw.user_id, draw.day)] += draw.minutes
            drawers[(draw.user_id, draw.day)].add(order_id)
    found: list[Finding] = []
    for key, minutes in sorted(drawn.items()):
        if minutes > source.bucket(*key) + _TOLERANCE_MINUTES:
            found.extend((o, "beyond_bucket") for o in sorted(drawers[key]))
    return found


def _unique(findings: list[Finding]) -> list[Finding]:
    return list(dict.fromkeys(findings))
