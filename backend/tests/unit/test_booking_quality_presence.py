"""
The capacity checks of the booking quality view
(quality/domain/services/booking_quality.py): minutes an operator booked
outside their default shift beyond the tolerance, work booked on a day the
operator is absent for the whole day, and operators without a shift left
unchecked.
"""

from datetime import UTC
from datetime import date
from datetime import datetime

from src.modules.fulfillment.domain.policies.booked_work import BookedOrder
from src.modules.quality.domain.services.booking_quality import BookingQualityOrder
from src.modules.quality.domain.services.booking_quality import OperatorPresence
from src.modules.quality.domain.services.booking_quality import compute_presence_findings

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
