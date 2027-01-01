"""
The constructive engine with people (engine/people.py, people_run.py):
with people who never run short it dates every order as it does with
people off; without people the planning inputs change no date;
with few people the validator passes its phases and draws and two runs of
one snapshot agree; a phase waits for its people and its machine waits
with it; a step that needs two people waits for the second one; a step no
crew is qualified for draws nothing; a tending load of half lets one person
run two machines; unattended processing runs on in the machine's
unattended hours; the machine's plannable share stretches its orders; a
kept window draws first and flags what its people lack; a crew without
minutes leaves the order undated; and the validator names every rule
a broken run with people breaks.
"""

import time
from dataclasses import replace
from datetime import UTC
from datetime import date
from datetime import datetime
from datetime import timedelta

from hypothesis import given
from hypothesis import strategies as st

from src.modules.fulfillment.domain.services.crew_capacity import CrewDefinition
from src.modules.fulfillment.domain.services.crew_capacity import PersonCapacity
from src.modules.fulfillment.domain.services.scheduling import build_machine_calendar
from src.modules.fulfillment.domain.services.scheduling.engine import EngineSnapshot
from src.modules.fulfillment.domain.services.scheduling.engine import repair_schedule
from src.modules.fulfillment.domain.services.scheduling.engine import repair_schedule_with_people
from src.modules.fulfillment.domain.services.scheduling.engine import score_people
from src.modules.fulfillment.domain.services.scheduling.engine import validate_schedule
from src.modules.fulfillment.domain.services.scheduling.engine.people import CREW_OVERLOAD
from src.modules.fulfillment.domain.services.scheduling.engine.people import NO_CREW_HOURS
from src.modules.fulfillment.domain.services.scheduling.engine.people import Draw
from src.modules.fulfillment.domain.services.scheduling.engine.people import with_unattended_hours
from src.modules.fulfillment.domain.services.scheduling.engine.planning import EnginePlanning
from src.modules.fulfillment.domain.services.scheduling.engine.planning import MachinePlanningRow
from src.modules.fulfillment.domain.services.scheduling.engine.planning import OrderPlanning
from src.modules.fulfillment.domain.services.scheduling.engine.planning import StepTimes
from src.modules.fulfillment.domain.value_objects.production_status import ProductionOrderStatus
from src.modules.fulfillment.domain.value_objects.work_interval import WorkInterval
from tests.unit.scheduling_engine._instances import MONDAY
from tests.unit.scheduling_engine._instances import NOW
from tests.unit.scheduling_engine._instances import WEEK
from tests.unit.scheduling_engine._instances import instances
from tests.unit.scheduling_engine._instances import placements
from tests.unit.scheduling_engine._people import METHOD
from tests.unit.scheduling_engine._people import neutral_machine
from tests.unit.scheduling_engine._people import with_ample_people
from tests.unit.scheduling_engine._people import with_scarce_people
from tests.unit.scheduling_service._helpers import make_context

CALENDAR = build_machine_calendar(WEEK, None, {}, zone=UTC)


@given(instances())
def test_people_who_never_run_short_change_no_date(snapshot) -> None:
    staffed = with_ample_people(snapshot)

    run = repair_schedule_with_people(staffed)

    assert placements(run.result) == placements(repair_schedule(staffed))
    assert run.result.machine_cursors == repair_schedule(staffed).machine_cursors
    assert validate_schedule(staffed, run.result, run.people) == []
    assert score_people(run.people).people_overload_minutes == 0


@given(st.data())
def test_with_few_people_every_phase_and_draw_keeps_the_rules(data) -> None:
    snapshot = data.draw(with_scarce_people(data.draw(instances(pools=True))))

    run = repair_schedule_with_people(snapshot)

    assert validate_schedule(snapshot, run.result, run.people) == []
    again = repair_schedule_with_people(snapshot)
    assert placements(again.result) == placements(run.result)
    assert again.people == run.people


@given(st.data())
def test_without_people_the_planning_inputs_change_nothing(data) -> None:
    snapshot = data.draw(with_scarce_people(data.draw(instances())))

    assert placements(repair_schedule(snapshot)) == placements(
        repair_schedule(replace(snapshot, planning=None))
    )


# ── small shops ──────────────────────────────────────────────────────────


def _person(user_id: int, *, share: float = 100.0, max_daily: int | None = None) -> PersonCapacity:
    return PersonCapacity(user_id, 1, CALENDAR, max_daily, share)


def _step(
    minutes: int,
    *,
    setup: int = 0,
    persons: int = 1,
    unattended: float | None = None,
    method: int = METHOD,
) -> StepTimes:
    return StepTimes(method, None, setup, minutes - setup, unattended, persons)


def _shop(
    queues: dict[int, list],
    steps: dict[int, StepTimes],
    people: tuple[PersonCapacity, ...],
    *,
    machines: dict[int, MachinePlanningRow] | None = None,
    manual: list | None = None,
) -> EngineSnapshot:
    members = frozenset(p.user_id for p in people)
    rows = machines or {machine_id: neutral_machine() for machine_id in (1, 2)}
    return EngineSnapshot(
        machine_queues=queues,
        machine_calendars={machine_id: CALENDAR for machine_id in rows},
        pool_queues={},
        pool_members={},
        manual_queue=manual or [],
        manual_calendar=CALENDAR,
        unassigned=[],
        now=NOW,
        planning=EnginePlanning(
            orders={order_id: OrderPlanning(2, (step,)) for order_id, step in steps.items()},
            machines=rows,
            crews=(CrewDefinition(1, members, frozenset({METHOD}), frozenset()),),
            people=people,
            absences={},
        ),
    )


def _order(order_id: int, minutes: int, *, sequence: int = 1, **changes: object):
    return replace(
        make_context(order_id=order_id, queue_sequence=sequence),
        estimated_duration_minutes=minutes,
        **changes,
    )


def _at(day: int, hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 7, day, hour, minute, tzinfo=UTC)


def _window(result, order_id: int) -> tuple[datetime | None, datetime | None]:
    found = {s.order_id: s for s in result.all_orders()}[order_id]
    return found.planned_start, found.planned_end


def test_a_phase_waits_for_its_people_and_its_machine_waits_with_it() -> None:
    """One person with 240 minutes a day: the first order takes them until
    14:00, the second on the other machine waits for the next day, and the
    third, behind it on that machine, follows it rather than starting."""
    snapshot = _shop(
        {1: [_order(1, 240)], 2: [_order(2, 120), _order(3, 60, sequence=2)]},
        {1: _step(240), 2: _step(120), 3: _step(60)},
        (_person(1, max_daily=240),),
    )

    run = repair_schedule_with_people(snapshot)

    assert _window(run.result, 1) == (_at(27, 10), _at(27, 14))
    assert _window(run.result, 2) == (_at(28, 8), _at(28, 10))
    assert _window(run.result, 3) == (_at(28, 10), _at(28, 11))
    assert run.people.orders[2].waited
    assert validate_schedule(snapshot, run.result, run.people) == []


def test_a_step_that_needs_two_people_waits_for_the_second() -> None:
    """Person 2 is absent on Monday, so the two-person setup waits until
    Tuesday, when both are there."""
    snapshot = _shop(
        {1: [_order(1, 60)]},
        {1: _step(60, setup=60, persons=2)},
        (_person(1), _person(2)),
    )
    snapshot = replace(
        snapshot, planning=replace(snapshot.planning, absences={(2, date(2026, 7, 27)): None})
    )

    run = repair_schedule_with_people(snapshot)

    assert _window(run.result, 1) == (_at(28, 8), _at(28, 9))
    (setup,) = run.people.orders[1].phases
    assert {piece.user_ids for piece in setup.pieces} == {(1, 2)}
    assert validate_schedule(snapshot, run.result, run.people) == []


def test_a_step_no_crew_is_qualified_for_draws_nothing() -> None:
    snapshot = _shop({1: [_order(1, 300)]}, {1: _step(300, method=99)}, (_person(1, max_daily=60),))

    run = repair_schedule_with_people(snapshot)

    assert _window(run.result, 1) == (_at(27, 10), _at(27, 15))
    assert run.people.orders[1].draws == ()


def test_half_a_tending_load_lets_one_person_run_two_machines() -> None:
    machines = {
        1: MachinePlanningRow(50.0, 0.0, 100.0, {}),
        2: MachinePlanningRow(50.0, 0.0, 100.0, {}),
    }
    snapshot = _shop(
        {1: [_order(1, 240)], 2: [_order(2, 240)]},
        {1: _step(240), 2: _step(240)},
        (_person(1, max_daily=240),),
        machines=machines,
    )

    run = repair_schedule_with_people(snapshot)

    assert _window(run.result, 1) == (_at(27, 10), _at(27, 14))
    assert _window(run.result, 2) == (_at(27, 10), _at(27, 14))
    assert sum(d.minutes for o in run.people.orders.values() for d in o.draws) == 240


def test_unattended_processing_runs_on_in_the_machines_unattended_hours() -> None:
    """Half of the 480 minutes need nobody: the attended half ends at 14:00,
    the rest runs to the end of the working day at 16:00 and on in the
    evening's unattended hours from 18:00."""
    evening = {0: (WorkInterval(18 * 60, 240),)}
    machines = {1: MachinePlanningRow(100.0, 0.0, 100.0, evening)}
    snapshot = _shop(
        {1: [_order(1, 480)]}, {1: _step(480, unattended=50.0)}, (_person(1),), machines=machines
    )

    run = repair_schedule_with_people(snapshot)

    assert _window(run.result, 1) == (_at(27, 10), _at(27, 20))
    assert validate_schedule(snapshot, run.result, run.people) == []


def test_the_machines_plannable_share_stretches_its_orders() -> None:
    machines = {1: MachinePlanningRow(100.0, 0.0, 50.0, {})}
    snapshot = _shop({1: [_order(1, 120)]}, {1: _step(120)}, (_person(1),), machines=machines)

    run = repair_schedule_with_people(snapshot)

    assert _window(run.result, 1) == (_at(27, 10), _at(27, 14))
    assert _window(repair_schedule(snapshot), 1) == (_at(27, 10), _at(27, 12))


def test_a_kept_window_draws_first_and_flags_what_its_people_lack() -> None:
    """The pinned order on machine 1 needs 240 minutes of the one person's
    120, so it draws them all and is flagged; the queued order on machine 2
    finds nobody left that day."""
    pinned = _order(
        1,
        240,
        pinned=True,
        existing_planned_start=_at(27, 10),
        existing_planned_end=_at(27, 14),
    )
    snapshot = _shop(
        {1: [pinned], 2: [_order(2, 60)]},
        {1: _step(240), 2: _step(60)},
        (_person(1, max_daily=120),),
    )

    run = repair_schedule_with_people(snapshot)

    kept = {s.order_id: s for s in run.result.all_orders()}[1]
    assert CREW_OVERLOAD in kept.conflicts
    assert run.people.orders[1].overload_minutes == 120
    assert _window(run.result, 2) == (_at(28, 8), _at(28, 9))
    assert score_people(run.people).people_overloaded_orders == 1
    assert validate_schedule(snapshot, run.result, run.people) == []


def test_an_order_whose_people_push_it_into_a_pinned_window_starts_after_it() -> None:
    """Order 2 fits before the pin on machine 1, but its one person spends
    the day's 120 minutes on order 1, so its phase waits for the next
    morning and would cross the pin there. It starts after the pin instead,
    whole."""
    pinned = _order(
        3,
        60,
        sequence=2,
        pinned=True,
        existing_planned_start=_at(28, 8, 30),
        existing_planned_end=_at(28, 9, 30),
    )
    snapshot = _shop(
        {1: [_order(2, 60), pinned], 2: [_order(1, 120)]},
        {1: _step(120), 2: _step(60)},
        (_person(1, max_daily=120),),
    )

    run = repair_schedule_with_people(snapshot)

    assert _window(run.result, 1) == (_at(27, 10), _at(27, 12))
    assert _window(run.result, 2) == (_at(28, 9, 30), _at(28, 10, 30))
    moved = {s.order_id: s for s in run.result.all_orders()}[2]
    assert moved.reason is not None and moved.reason.previous_order_id == 3
    assert validate_schedule(snapshot, run.result, run.people) == []


def test_a_crew_of_only_deactivated_people_leaves_the_order_undated() -> None:
    """They stay members of the crew, but none of them is among the people."""
    shop = _shop({1: [_order(1, 60)]}, {1: _step(60)}, (_person(1),))
    assert shop.planning is not None
    snapshot = replace(shop, planning=replace(shop.planning, people=()))

    (scheduled,) = repair_schedule_with_people(snapshot).result.by_machine[1]

    assert (scheduled.planned_start, scheduled.planned_end) == (None, None)
    assert NO_CREW_HOURS in scheduled.conflicts


def test_a_crew_without_minutes_leaves_the_order_undated() -> None:
    snapshot = _shop({1: [_order(1, 60)]}, {1: _step(60)}, (_person(1, share=0.0),))

    run = repair_schedule_with_people(snapshot)

    (scheduled,) = run.result.by_machine[1]
    assert (scheduled.planned_start, scheduled.planned_end) == (None, None)
    assert NO_CREW_HOURS in scheduled.conflicts
    assert score_people(run.people).no_crew_hours_orders == 1


def test_manual_work_shares_its_crews_minutes() -> None:
    """Two manual orders of 180 minutes and one person with 240: the second
    gets the 60 minutes left that day and the rest the next morning, where
    the engine with people off runs both at once."""
    snapshot = _shop(
        {},
        {1: _step(180), 2: _step(180)},
        (_person(1, max_daily=240),),
        manual=[_order(1, 180), _order(2, 180)],
    )

    run = repair_schedule_with_people(snapshot)

    assert _window(run.result, 1) == (_at(27, 10), _at(27, 13))
    assert _window(run.result, 2) == (_at(27, 10), _at(28, 10))
    assert _window(repair_schedule(snapshot), 2) == (_at(27, 10), _at(27, 13))


def test_a_running_order_draws_only_from_now_on_and_no_setup() -> None:
    running = _order(
        1,
        240,
        status=ProductionOrderStatus.IN_PROGRESS,
        actual_start=_at(27, 8),
    )
    snapshot = _shop({1: [running]}, {1: _step(240, setup=60)}, (_person(1),))

    run = repair_schedule_with_people(snapshot)

    record = run.people.orders[1]
    assert record.kept
    assert [phase.spec.kind for phase in record.phases] == ["attended"]
    assert sum(d.minutes for d in record.draws) == 120


def test_the_validator_names_every_rule_a_broken_run_with_people_breaks() -> None:
    snapshot = _shop({1: [_order(1, 240)]}, {1: _step(240)}, (_person(1, max_daily=240),))
    run = repair_schedule_with_people(snapshot)
    record = run.people.orders[1]
    (phase,) = record.phases
    stranger = replace(phase.pieces[0], user_ids=(99,))
    short = replace(phase.pieces[0], end=_at(27, 13))
    broken = replace(
        record,
        phases=(replace(phase, pieces=(stranger,)), replace(phase, pieces=(short,))),
        draws=(*record.draws, Draw(1, date(2026, 7, 27), 60.0)),
    )

    violations = validate_schedule(snapshot, run.result, replace(run.people, orders={1: broken}))

    assert {v.rule for v in violations} == {
        "beyond_bucket",
        "phase_minutes",
        "phase_order",
        "phase_outside_working_time",
        "unqualified_person",
    }


# ── a machine that never pauses ──────────────────────────────────────────

ALWAYS = build_machine_calendar(dict.fromkeys(range(7), 1440), None, {}, zone=UTC)
NEVER = build_machine_calendar(dict.fromkeys(range(7), 0), None, {}, zone=UTC)


def _round_the_clock(orders: int, persons: int, people: tuple[PersonCapacity, ...]):
    """Machine 1 never pauses, machine 2 works the plant's hours without
    people. Order 900 is on machine 2."""
    queue = [_order(n, 60, sequence=n) for n in range(1, orders + 1)]
    steps = {n: _step(60, setup=30, persons=persons) for n in range(1, orders + 1)}
    snapshot = _shop({1: queue, 2: [_order(900, 60)]}, {**steps, 900: _step(60, method=99)}, people)
    return replace(snapshot, machine_calendars={1: ALWAYS, 2: CALENDAR})


def test_a_crew_without_a_shift_leaves_only_its_own_orders_undated() -> None:
    """The calendar ran out while the engine looked for somebody, and that
    error stopped the dates of the whole shop."""
    nobody_on_shift = replace(_person(1), shift_calendar=NEVER)

    run = repair_schedule_with_people(_round_the_clock(1, 1, (nobody_on_shift,)))

    (scheduled,) = run.result.by_machine[1]
    assert scheduled.planned_start is None
    assert NO_CREW_HOURS in scheduled.conflicts
    assert _window(run.result, 900) == (_at(27, 10), _at(27, 11))


def test_a_crew_that_is_too_small_does_not_use_up_the_time_of_the_shop() -> None:
    """One window of ten years was searched shift by shift for every order,
    about two seconds each. Twenty orders have to stay far below that."""
    started = time.perf_counter()
    run = repair_schedule_with_people(_round_the_clock(20, 2, (_person(1),)))

    assert time.perf_counter() - started < 5
    assert all(s.planned_start is None for s in run.result.by_machine[1])
    assert _window(run.result, 900) == (_at(27, 10), _at(27, 11))


def test_many_orders_on_a_machine_that_never_pauses_stay_within_the_time_budget() -> None:
    """Every order looked up ten years of shifts for each of its people, so
    three hundred orders took longer than the time budget and the whole shop
    kept its old dates."""
    people = tuple(_person(n) for n in range(1, 6))
    snapshot = _round_the_clock(300, 1, people)

    started = time.perf_counter()
    run = repair_schedule_with_people(snapshot)

    assert time.perf_counter() - started < 5
    assert all(s.planned_start is not None for s in run.result.by_machine[1])
    assert validate_schedule(snapshot, run.result, run.people) == []


def test_a_machine_that_never_pauses_waits_for_the_next_shift() -> None:
    run = repair_schedule_with_people(_round_the_clock(1, 1, (_person(1, max_daily=30),)))
    start, end = _window(run.result, 1)
    assert start is not None
    assert end is not None
    assert start == _at(27, 10)
    assert end > start


def test_unattended_hours_never_open_a_day_the_calendar_closes() -> None:
    evening = {day: (WorkInterval(18 * 60, 240),) for day in range(7)}
    closed, short, sunday = MONDAY, MONDAY + timedelta(days=1), MONDAY + timedelta(days=6)
    morning = WorkInterval(8 * 60, 120)
    calendar = build_machine_calendar(
        {day: (morning,) if day < 5 else () for day in range(7)},
        None,
        {closed: (), short: (morning,)},
        zone=UTC,
        holidays=(),
    )

    merged = with_unattended_hours(calendar, evening)

    assert merged.intervals_on(closed) == ()
    assert merged.intervals_on(short) == (morning, evening[1][0])
    assert merged.intervals_on(sunday) == evening[6]
