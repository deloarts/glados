"""
A person's shift exceptions as the crew load and the engine read them: the
calendar people_capacities builds from the default shift with the exception
days on top, the bucket that reads an exception day first, a named shift
that opens a plant holiday, the crew load rows that follow the shift worked
each day, the rules for a day without shift hours and for archived shifts,
and a snapshot that carries an exception day through its stored form.
"""

from datetime import UTC
from datetime import date
from datetime import datetime
from datetime import timedelta

import pytest

from src.modules.fulfillment.application.services.crew_load_service import CrewLoadSources
from src.modules.fulfillment.application.services.crew_load_service import people_capacities
from src.modules.fulfillment.application.services.crew_load_service import shift_calendars
from src.modules.fulfillment.domain.entities.crew import Crew
from src.modules.fulfillment.domain.entities.crew import CrewMember
from src.modules.fulfillment.domain.entities.person_planning import PersonPlanning
from src.modules.fulfillment.domain.entities.person_planning import PersonShiftException
from src.modules.fulfillment.domain.entities.shift import Shift
from src.modules.fulfillment.domain.errors import InvalidPlanningValueError
from src.modules.fulfillment.domain.errors import ShiftArchivedError
from src.modules.fulfillment.domain.errors import ShiftExceptionWithoutShiftError
from src.modules.fulfillment.domain.services.crew_capacity import CrewDefinition
from src.modules.fulfillment.domain.services.crew_capacity import CrewLoadInput
from src.modules.fulfillment.domain.services.crew_capacity import OrderDemand
from src.modules.fulfillment.domain.services.crew_capacity import StepDemand
from src.modules.fulfillment.domain.services.crew_capacity import bucket_minutes
from src.modules.fulfillment.domain.services.crew_capacity import compute_crew_load
from src.modules.fulfillment.domain.services.crew_rules import CrewRules
from src.modules.fulfillment.domain.services.scheduling.engine.planning import EnginePlanning
from src.modules.fulfillment.domain.services.scheduling.engine.snapshot import EngineSnapshot
from src.modules.fulfillment.domain.services.scheduling.engine.snapshot import snapshot_from_json
from src.modules.fulfillment.domain.services.scheduling.engine.snapshot import snapshot_to_json
from src.modules.fulfillment.domain.services.scheduling.machine_calendar import MachineCalendar
from src.modules.fulfillment.domain.services.scheduling.machine_calendar import (
    build_machine_calendar,
)
from src.modules.fulfillment.domain.value_objects.work_interval import WorkInterval

MONDAY = date(2026, 3, 2)
TUESDAY = MONDAY + timedelta(days=1)
SATURDAY = MONDAY + timedelta(days=5)
HOLIDAY = MONDAY + timedelta(days=2)
NOW = datetime(2026, 3, 2, 6, tzinfo=UTC)
EARLY = 1
LATE = 2
# Monday to Friday, early 06:00 to 14:00 in two parts, late 14:00 to 22:00.
EARLY_HOURS = {
    d: [WorkInterval(6 * 60, 240), WorkInterval(10 * 60, 240)] if d < 5 else [] for d in range(7)
}
LATE_HOURS = {d: [WorkInterval(14 * 60, 480)] if d < 5 else [] for d in range(7)}
PLANT = MachineCalendar(weekly={}, exceptions={}, zone=UTC, holidays=frozenset({HOLIDAY}))


def _shift(shift_id: int, hours) -> Shift:
    return Shift(
        id=shift_id,
        created=NOW,
        changed=None,
        changes=[],
        archived=False,
        name=f"Shift {shift_id}",
        weekly_hours=hours,
        note=None,
        creator_id=1,
    )


def _exception(user_id, day, shift_id=None, extra=None) -> PersonShiftException:
    return PersonShiftException(
        id=0,
        user_id=user_id,
        exception_date=day,
        shift_id=shift_id,
        extra_minutes=extra,
        entered_by_id=1,
        created=NOW,
    )


def _sources(exceptions, default_shifts=None) -> CrewLoadSources:
    default_shifts = default_shifts if default_shifts is not None else {1: EARLY, 2: None}
    return CrewLoadSources(
        crews=[
            Crew(
                id=10,
                created=NOW,
                changed=None,
                changes=[],
                archived=False,
                name="Milling",
                note=None,
                members=[CrewMember(user_id) for user_id in default_shifts],
                fabrication_method_ids=[1],
            )
        ],
        plannings={
            user_id: PersonPlanning(
                id=user_id, user_id=user_id, default_shift_id=shift_id, plannable_share=100.0
            )
            for user_id, shift_id in default_shifts.items()
        },
        shifts={EARLY: _shift(EARLY, EARLY_HOURS), LATE: _shift(LATE, LATE_HOURS)},
        absences=[],
        machines={},
        shift_exceptions=exceptions,
    )


def _capacities(exceptions, default_shifts=None):
    return {p.user_id: p for p in people_capacities(_sources(exceptions, default_shifts), PLANT)}


def test_a_named_shift_replaces_the_default_shift_on_its_day() -> None:
    person = _capacities([_exception(1, MONDAY, shift_id=LATE)])[1]

    assert person.shift_id == EARLY
    assert person.shift_calendar is not None
    assert person.shift_calendar.intervals_on(MONDAY) == (WorkInterval(14 * 60, 480),)
    assert person.shift_calendar.intervals_on(TUESDAY) == tuple(EARLY_HOURS[1])
    assert bucket_minutes(person, MONDAY, {}) == pytest.approx(480)


def test_extra_minutes_lengthen_the_interval_that_ends_last() -> None:
    person = _capacities([_exception(1, MONDAY, extra=90), _exception(1, TUESDAY, LATE, 30)])[1]

    assert person.shift_calendar is not None
    assert person.shift_calendar.intervals_on(MONDAY) == (
        WorkInterval(6 * 60, 240),
        WorkInterval(10 * 60, 330),
    )
    assert person.shift_calendar.intervals_on(TUESDAY) == (WorkInterval(14 * 60, 510),)
    assert bucket_minutes(person, MONDAY, {}) == pytest.approx(570)


def test_a_named_shift_opens_a_holiday_and_extra_minutes_alone_do_not() -> None:
    opened = _capacities([_exception(1, HOLIDAY, shift_id=LATE, extra=60)])[1]
    closed = _capacities([_exception(1, HOLIDAY, extra=60)])[1]

    assert bucket_minutes(opened, HOLIDAY, {}) == pytest.approx(540)
    assert bucket_minutes(closed, HOLIDAY, {}) == 0


def test_without_a_default_shift_only_the_exception_days_have_hours() -> None:
    person = _capacities([_exception(2, SATURDAY - timedelta(days=1), shift_id=LATE)])[2]

    assert person.shift_id is None
    assert person.shift_calendar is not None
    assert person.shift_calendar.weekly == {}
    assert bucket_minutes(person, SATURDAY - timedelta(days=1), {}) == pytest.approx(480)
    assert bucket_minutes(person, MONDAY, {}) == 0


def test_a_person_without_shift_or_exceptions_has_no_calendar() -> None:
    assert _capacities([])[2].shift_calendar is None


def _load(exceptions, default_shifts, windows):
    sources = _sources(exceptions, default_shifts)
    calendars = shift_calendars(sources, PLANT)
    order = OrderDemand(
        order_id=1,
        windows=windows,
        steps=(StepDemand(1, None, 0.0, 60.0 * len(windows), 0.0, 100.0, 1),),
    )
    return compute_crew_load(
        CrewLoadInput(
            crews=[CrewDefinition(10, frozenset(default_shifts), frozenset({1}), frozenset())],
            people=people_capacities(sources, PLANT),
            absences={},
            orders=[order],
            zone=UTC,
            zone_today=MONDAY,
            range_first=MONDAY,
            range_last=MONDAY + timedelta(days=6),
            shift_calendars=calendars,
            shift_days={
                (e.user_id, e.exception_date): e.shift_id
                for e in exceptions
                if e.shift_id is not None
            },
        )
    )


def _hour(day: date, hour: int) -> tuple[datetime, datetime]:
    start = datetime(day.year, day.month, day.day, hour, tzinfo=UTC)
    return (start, start + timedelta(hours=1))


def test_the_crew_load_counts_a_person_in_the_row_of_the_shift_worked_that_day() -> None:
    # Person 1 works the late shift on Monday: their Monday minutes and the
    # demand at 15:00 that day meet in the late row, while 15:00 on Tuesday,
    # when nobody works the late shift, stays outside every shift.
    load = _load(
        [_exception(1, MONDAY, shift_id=LATE)],
        {1: EARLY},
        (_hour(MONDAY, 15), _hour(TUESDAY, 15)),
    )

    rows = load.crews[10].by_shift
    assert rows[LATE][MONDAY].demand == pytest.approx(60)
    assert rows[LATE][MONDAY].available == pytest.approx(480)
    assert rows[None][MONDAY].demand == pytest.approx(60)
    # Tuesday, Thursday and Friday; the holiday on Wednesday is closed.
    assert rows[EARLY][MONDAY].available == pytest.approx(3 * 480)


def test_a_named_shift_opens_the_holiday_in_the_crew_load_rows_too() -> None:
    load = _load(
        [_exception(1, HOLIDAY, shift_id=LATE)],
        {1: EARLY},
        (_hour(HOLIDAY, 15),),
    )

    rows = load.crews[10].by_shift
    assert rows[LATE][MONDAY].demand == pytest.approx(60)
    assert rows[LATE][MONDAY].available == pytest.approx(480)


def test_without_a_default_shift_the_exception_days_count_in_the_named_shift_row() -> None:
    load = _load([_exception(2, MONDAY, shift_id=LATE)], {2: None}, (_hour(MONDAY, 15),))

    rows = load.crews[10].by_shift
    assert rows[LATE][MONDAY].available == pytest.approx(480)
    assert rows[LATE][MONDAY].demand == pytest.approx(60)


def test_extra_minutes_alone_need_the_default_shift_to_have_hours_that_day() -> None:
    early = _shift(EARLY, EARLY_HOURS)
    holidays = frozenset({HOLIDAY})

    CrewRules.assert_valid_shift_exception(MONDAY, 30, None, early, holidays)
    with pytest.raises(ShiftExceptionWithoutShiftError):
        CrewRules.assert_valid_shift_exception(MONDAY, 30, None, None, holidays)
    with pytest.raises(ShiftExceptionWithoutShiftError):
        CrewRules.assert_valid_shift_exception(SATURDAY, 30, None, early, holidays)
    with pytest.raises(ShiftExceptionWithoutShiftError):
        CrewRules.assert_valid_shift_exception(HOLIDAY, 30, None, early, holidays)
    with pytest.raises(InvalidPlanningValueError):
        CrewRules.assert_valid_shift_exception(MONDAY, None, None, early, holidays)


def test_a_named_shift_needs_hours_that_day_and_opens_a_holiday() -> None:
    late = _shift(LATE, LATE_HOURS)
    holidays = frozenset({HOLIDAY})

    CrewRules.assert_valid_shift_exception(HOLIDAY, None, late, None, holidays)
    CrewRules.assert_valid_shift_exception(HOLIDAY, 30, late, None, holidays)
    # A shift without hours that day would hide a day off; that is an absence.
    with pytest.raises(ShiftExceptionWithoutShiftError):
        CrewRules.assert_valid_shift_exception(SATURDAY, None, late, None, holidays)


def test_an_archived_shift_is_kept_but_not_newly_named() -> None:
    late = _shift(LATE, LATE_HOURS)
    late.archived = True

    CrewRules.assert_shift_usable(late, kept_shift_id=LATE)
    with pytest.raises(ShiftArchivedError):
        CrewRules.assert_shift_usable(late, kept_shift_id=None)
    with pytest.raises(ShiftArchivedError):
        CrewRules.assert_shift_usable(late, kept_shift_id=EARLY)


def test_a_snapshot_carries_an_exception_day_through_its_stored_form() -> None:
    people = tuple(people_capacities(_sources([_exception(1, MONDAY, LATE, 30)]), PLANT))
    calendar = build_machine_calendar({d: 480 for d in range(7)}, None, {}, zone=UTC)
    snapshot = EngineSnapshot(
        machine_queues={},
        machine_calendars={},
        pool_queues={},
        pool_members={},
        manual_queue=[],
        manual_calendar=calendar,
        unassigned=[],
        now=NOW,
        planning=EnginePlanning(
            orders={},
            machines={},
            crews=(CrewDefinition(10, frozenset({1, 2}), frozenset({1}), frozenset()),),
            people=people,
            absences={},
        ),
    )
    document = snapshot_to_json(snapshot)

    again = snapshot_from_json(document)

    assert again.planning is not None
    assert snapshot_to_json(again) == document
    [person, _] = again.planning.people
    assert person.shift_calendar == people[0].shift_calendar
    assert bucket_minutes(person, MONDAY, {}) == pytest.approx(510)
    assert bucket_minutes(person, TUESDAY, {}) == pytest.approx(480)
