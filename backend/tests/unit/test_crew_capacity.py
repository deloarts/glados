"""
The crew load's arithmetic (domain/services/crew_capacity.py): a person's
bucket from shift, share, daily maximum, absences and holidays; a step's
people minutes from setup, attended processing, the tending load and the
people it needs; and the load per crew, shift and week, with a person in
two crews counted in both and the shop row counting everybody once.
"""

from datetime import UTC
from datetime import date
from datetime import datetime
from datetime import timedelta

import pytest

from src.modules.fulfillment.domain.services.crew_capacity import CrewDefinition
from src.modules.fulfillment.domain.services.crew_capacity import CrewLoadInput
from src.modules.fulfillment.domain.services.crew_capacity import OrderDemand
from src.modules.fulfillment.domain.services.crew_capacity import PersonCapacity
from src.modules.fulfillment.domain.services.crew_capacity import StepDemand
from src.modules.fulfillment.domain.services.crew_capacity import bucket_minutes
from src.modules.fulfillment.domain.services.crew_capacity import compute_crew_load
from src.modules.fulfillment.domain.services.scheduling.machine_calendar import (
    build_machine_calendar,
)
from src.modules.fulfillment.domain.value_objects.work_interval import WorkInterval

MONDAY = date(2026, 3, 2)
EARLY = {d: (WorkInterval(6 * 60, 480),) if d < 5 else () for d in range(7)}
LATE = {d: (WorkInterval(13 * 60, 480),) if d < 5 else () for d in range(7)}


def _calendar(weekly, holidays=()):
    return build_machine_calendar(weekly, None, {}, zone=UTC, holidays=holidays)


def _person(user_id=1, shift_id=1, weekly=EARLY, share=100.0, cap=None, holidays=()):
    return PersonCapacity(
        user_id=user_id,
        shift_id=shift_id,
        shift_calendar=_calendar(weekly, holidays) if shift_id else None,
        max_daily_minutes=cap,
        plannable_share=share,
    )


def _step(minutes_setup=0.0, processing=0.0, unattended=0.0, tending=100.0, persons=1, method=1):
    return StepDemand(
        fabrication_method_id=method,
        inspection_method_id=None,
        setup_minutes=minutes_setup,
        processing_minutes=processing,
        unattended_share=unattended,
        tending_load=tending,
        persons_required=persons,
    )


def _at(day: date, hour: int) -> datetime:
    return datetime(day.year, day.month, day.day, hour, tzinfo=UTC)


def test_a_bucket_is_the_shift_times_the_share_capped_less_a_part_absence() -> None:
    person = _person(share=85.0, cap=400)

    assert bucket_minutes(person, MONDAY, {}) == 400
    assert bucket_minutes(_person(share=85.0), MONDAY, {}) == pytest.approx(408)
    assert bucket_minutes(person, MONDAY, {(1, MONDAY): 100}) == 300
    assert bucket_minutes(person, MONDAY, {(1, MONDAY): None}) == 0


def test_no_shift_a_holiday_or_a_weekend_leave_nothing() -> None:
    assert bucket_minutes(_person(shift_id=None), MONDAY, {}) == 0
    assert bucket_minutes(_person(holidays=[MONDAY]), MONDAY, {}) == 0
    assert bucket_minutes(_person(), MONDAY + timedelta(days=5), {}) == 0


def test_a_step_needs_setup_and_attended_processing_per_person() -> None:
    step = _step(minutes_setup=30, processing=100, unattended=40, tending=50, persons=2)

    # 30 setup plus 100 * 0.6 attended * 0.5 tending, for two people.
    assert step.people_minutes == pytest.approx((30 + 30) * 2)


def _load(people, crews, orders, first=MONDAY, last=MONDAY + timedelta(days=6)):
    return compute_crew_load(
        CrewLoadInput(
            crews=crews,
            people=people,
            absences={},
            orders=orders,
            zone=UTC,
            zone_today=MONDAY,
            range_first=first,
            range_last=last,
        )
    )


def _crew(crew_id, members, methods=(1,)):
    return CrewDefinition(crew_id, frozenset(members), frozenset(methods), frozenset())


def test_demand_lands_in_the_shift_it_falls_into() -> None:
    order = OrderDemand(
        order_id=1,
        # 12:00 to 16:00: an hour in the early shift alone, an hour shared
        # by both, two in the late shift alone.
        windows=((_at(MONDAY, 12), _at(MONDAY, 16)),),
        steps=(_step(processing=240),),
    )
    people = [_person(1, 1, EARLY), _person(2, 2, LATE)]

    load = _load(people, [_crew(10, {1, 2})], [order])

    rows = load.crews[10].by_shift
    assert rows[1][MONDAY].demand == pytest.approx(60 + 30)
    assert rows[2][MONDAY].demand == pytest.approx(30 + 120)
    assert rows[1][MONDAY].available == pytest.approx(5 * 480)
    assert load.shop[MONDAY].demand == pytest.approx(240)


def test_time_outside_every_shift_has_no_shift() -> None:
    order = OrderDemand(1, ((_at(MONDAY, 2), _at(MONDAY, 4)),), (_step(processing=120),))

    load = _load([_person()], [_crew(10, {1})], [order])

    assert load.crews[10].by_shift[None][MONDAY].demand == pytest.approx(120)


def test_a_person_in_two_crews_counts_in_both_and_once_in_the_shop() -> None:
    order = OrderDemand(1, ((_at(MONDAY, 8), _at(MONDAY, 10)),), (_step(processing=120),))

    load = _load([_person()], [_crew(10, {1}), _crew(11, {1})], [order])

    for crew_id in (10, 11):
        assert load.crews[crew_id].four_weeks.demand == pytest.approx(120)
        assert load.crews[crew_id].four_weeks.available == pytest.approx(20 * 480)
    assert load.shop_four_weeks.available == pytest.approx(20 * 480)
    assert load.shop_four_weeks.demand == pytest.approx(120)


def test_demand_of_a_method_without_a_crew_is_uncovered() -> None:
    order = OrderDemand(1, ((_at(MONDAY, 8), _at(MONDAY, 10)),), (_step(processing=60, method=2),))

    load = _load([_person()], [_crew(10, {1})], [order])

    assert load.uncovered[MONDAY] == pytest.approx(60)
    assert load.crews[10].four_weeks.demand == 0


def test_the_weeks_start_today_and_the_four_weeks_ignore_the_range() -> None:
    later = MONDAY + timedelta(days=14)
    order = OrderDemand(1, ((_at(later, 8), _at(later, 9)),), (_step(processing=60),))

    load = _load([_person()], [_crew(10, {1})], [order])

    assert load.weeks == [MONDAY]
    assert load.shop[MONDAY].demand == 0
    assert load.shop_four_weeks.demand == pytest.approx(60)
