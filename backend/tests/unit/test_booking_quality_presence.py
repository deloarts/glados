"""
The capacity checks of the booking quality view
(quality/domain/services/booking_quality.py): minutes an operator booked
outside their default shift beyond the tolerance, work booked on a day the
operator is absent for the whole day, and operators without a shift left
unchecked. The use case reads the shift the operator worked, their default
shift with their shift exceptions on top, and a partial absence leaves it as
it is.
"""

from datetime import UTC
from datetime import date
from datetime import datetime
from datetime import timedelta

from src.modules.fulfillment.domain.entities.crew import Crew
from src.modules.fulfillment.domain.entities.crew import CrewMember
from src.modules.fulfillment.domain.entities.person_planning import PersonAbsence
from src.modules.fulfillment.domain.entities.person_planning import PersonPlanning
from src.modules.fulfillment.domain.entities.person_planning import PersonShiftException
from src.modules.fulfillment.domain.entities.shift import Shift
from src.modules.fulfillment.domain.policies.booked_work import BookedOrder
from src.modules.fulfillment.domain.value_objects.work_interval import WorkInterval
from src.modules.quality.application.use_cases.production_kpi.compute_production_kpis import (
    ComputeProductionKpis,
)
from src.modules.quality.domain.services.booking_quality import BookingQualityOrder
from src.modules.quality.domain.services.booking_quality import OperatorPresence
from src.modules.quality.domain.services.booking_quality import compute_presence_findings
from src.modules.quality.ports.outbound.repositories.production_kpi_repository import KpiPeriod

MONDAY = date(2026, 3, 2)
OPERATOR = 7


def _at(hour: int) -> datetime:
    return datetime(2026, 3, 2, hour, tzinfo=UTC)


def _order(start: int, end: int) -> BookingQualityOrder:
    return BookingQualityOrder(
        order_id=1,
        production_order_number="PO-1",
        lot_id=2,
        lot_number="LOT-2",
        machine_id=None,
        completed=True,
        has_assessment=True,
        booked=BookedOrder(
            actual_start=_at(start),
            actual_end=_at(end),
            canceled_at=None,
            quantity=1,
            first_started_operator_id=OPERATOR,
            interruptions=(),
            completions=(),
        ),
    )


EARLY = ((_at(6), _at(14)),)


def _findings(order, *, shift=EARLY, absent=frozenset()):
    return compute_presence_findings(
        [order],
        period_start=_at(0),
        period_end=_at(23),
        now=_at(23),
        presence=OperatorPresence(
            shift_windows_for=lambda _op, _s, _e: shift,
            absent_days={OPERATOR: absent},
            zone=UTC,
        ),
    )


def test_minutes_beyond_the_shift_are_reported_past_the_tolerance() -> None:
    late = _findings(_order(10, 16))
    short = _findings(_order(10, 14))

    [finding] = late.outside_shift
    assert (finding.operator_id, finding.outside_minutes, finding.booked_minutes) == (
        OPERATOR,
        120,
        360,
    )
    assert short.outside_shift == ()


def test_an_operator_without_a_shift_is_not_checked() -> None:
    assert _findings(_order(10, 20), shift=None).outside_shift == ()


def test_work_on_a_full_day_of_absence_is_reported() -> None:
    [finding] = _findings(_order(8, 10), absent=frozenset({MONDAY})).absent_day_bookings

    assert (finding.day, finding.booked_minutes) == (MONDAY, 120)


EARLY_SHIFT = 1
LATE_SHIFT = 2
# Monday to Friday, early 06:00 to 14:00 and late 14:00 to 22:00.
SHIFT_HOURS = {
    EARLY_SHIFT: {d: [WorkInterval(6 * 60, 480)] if d < 5 else [] for d in range(7)},
    LATE_SHIFT: {d: [WorkInterval(14 * 60, 480)] if d < 5 else [] for d in range(7)},
}


class _Crews:
    async def get_all(self) -> list[Crew]:
        return [
            Crew(
                id=1,
                created=_at(0),
                changed=None,
                changes=[],
                archived=False,
                name="Milling",
                note=None,
                members=[CrewMember(OPERATOR, full_name="Ada")],
            )
        ]


class _Shifts:
    async def get_by_ids(self, ids: list[int]) -> list[Shift]:
        return [
            Shift(
                id=shift_id,
                created=_at(0),
                changed=None,
                changes=[],
                archived=False,
                name=f"Shift {shift_id}",
                weekly_hours=SHIFT_HOURS[shift_id],
                note=None,
                creator_id=1,
            )
            for shift_id in ids
        ]


class _Presence:
    def __init__(self, exceptions=(), absences=()) -> None:
        self._exceptions = list(exceptions)
        self._absences = list(absences)

    async def get_people_by_user_ids(self, user_ids: list[int]) -> list[PersonPlanning]:
        return [PersonPlanning(id=1, user_id=OPERATOR, default_shift_id=EARLY_SHIFT)]

    async def get_absences(self, user_ids, date_from, date_to) -> list[PersonAbsence]:
        return self._absences

    async def get_shift_exceptions(self, user_ids, date_from, date_to):
        return self._exceptions


class _Calendars:
    async def get_holidays(self) -> list:
        return []


async def _use_case_findings(order, *, exceptions=(), absences=()):
    use_case = ComputeProductionKpis(
        kpi_repo=None,
        scheduling_repos=None,
        machine_repo=None,
        pool_repo=None,
        calendar_repo=_Calendars(),
        settings_repo=None,
        downtime_repo=None,
        crews=_Crews(),
        shifts=_Shifts(),
        presence=_Presence(exceptions, absences),
    )
    findings, _names = await use_case._presence_findings(
        [order],
        KpiPeriod(date_from=MONDAY, date_to=MONDAY, zone=UTC),
        _at(0),
        _at(0) + timedelta(days=1),
        _at(23),
    )
    return findings


def _shift_exception(shift_id=None, extra=None) -> PersonShiftException:
    return PersonShiftException(
        id=1,
        user_id=OPERATOR,
        exception_date=MONDAY,
        shift_id=shift_id,
        extra_minutes=extra,
        entered_by_id=1,
        created=_at(0),
    )


async def test_another_shift_on_that_day_moves_the_window() -> None:
    late_work = _order(14, 20)

    default = await _use_case_findings(late_work)
    moved = await _use_case_findings(late_work, exceptions=[_shift_exception(LATE_SHIFT)])

    assert [f.outside_minutes for f in default.outside_shift] == [360]
    assert moved.outside_shift == ()


async def test_extra_minutes_extend_the_end_of_the_shift() -> None:
    overrun = _order(10, 16)

    default = await _use_case_findings(overrun)
    extended = await _use_case_findings(overrun, exceptions=[_shift_exception(extra=120)])

    assert [f.outside_minutes for f in default.outside_shift] == [120]
    assert extended.outside_shift == ()


async def test_a_partial_absence_changes_nothing() -> None:
    absence = PersonAbsence(
        id=1, user_id=OPERATOR, absence_date=MONDAY, minutes=240, entered_by_id=1, created=_at(0)
    )

    inside = await _use_case_findings(_order(6, 14), absences=[absence])
    overrun = await _use_case_findings(_order(10, 16), absences=[absence])

    assert (inside.outside_shift, inside.absent_day_bookings) == ((), ())
    assert [f.outside_minutes for f in overrun.outside_shift] == [120]
    assert overrun.absent_day_bookings == ()
