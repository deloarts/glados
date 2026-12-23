"""
The booking quality view: where the bookings of the production orders do
not yet carry what the planning features will read from them.

Three findings come from the bookings alone. An order that ran through
hours without working time was probably left running, so its booked work
overstates what it took. A final completion without an assessment leaves
the order without the operator's own minutes. A manual pause without a
cause cannot be counted by cause. Lot holds have no cause by design and are
never counted, and pauses booked before the planning settings'
booking_quality_since are left out, since no cause could be picked then.

Two more come from the bookings against what planning knows about the
operators: minutes an operator booked outside the shift they worked, with
the same tolerance, and work booked on a day the operator is entered as
absent for the whole day. The shift worked is the default shift with the
person's shift exceptions on top, so a day on another shift or with extra
minutes is read as entered, while a partial absence leaves the shift as it
is. Only crew members are checked, and the shift check skips those with
neither a default shift nor an exception. The default shift is the current
one, since no history of it is kept, so a change of shift reads back over
the past.
The findings tell the planners how far the bookings can be trusted, long
before anything is learned from them.
"""

from collections.abc import Callable
from collections.abc import Iterable
from collections.abc import Mapping
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from datetime import datetime
from datetime import timedelta
from datetime import tzinfo

from src.modules.fulfillment.domain.policies.booked_work import BookedOrder
from src.modules.fulfillment.domain.policies.booked_work import Window
from src.modules.fulfillment.domain.policies.booked_work import WorkSpan
from src.modules.fulfillment.domain.policies.booked_work import clip_to_windows
from src.modules.fulfillment.domain.policies.booked_work import derive_work_spans
from src.shared_kernel.domain.services.clock import as_utc

# Booked work outside working time below this many minutes is a late
# booking at the end of a shift, not an order left running.
OUTSIDE_WORKING_TIME_TOLERANCE_MINUTES = 30


@dataclass(frozen=True)
class BookingQualityOrder:
    """One production order with bookings in the period."""

    order_id: int
    production_order_number: str
    lot_id: int
    lot_number: str
    machine_id: int | None
    completed: bool
    has_assessment: bool
    booked: BookedOrder


@dataclass(frozen=True)
class OutsideWorkingTimeFinding:
    order_id: int
    production_order_number: str
    lot_id: int
    lot_number: str
    machine_id: int | None
    booked_minutes: int
    outside_minutes: int


@dataclass(frozen=True)
class MissingAssessmentFinding:
    order_id: int
    production_order_number: str
    lot_id: int
    lot_number: str
    machine_id: int | None
    completed_at: datetime


@dataclass(frozen=True)
class UncausedPause:
    """One manual pause booked without a cause."""

    order_id: int
    production_order_number: str
    lot_id: int
    lot_number: str
    machine_id: int | None
    paused_at: datetime
    operator_id: int | None


@dataclass(frozen=True)
class BookingQuality:
    orders_with_bookings: int
    outside_working_time: tuple[OutsideWorkingTimeFinding, ...]
    final_completions: int
    missing_assessments: tuple[MissingAssessmentFinding, ...]
    manual_pauses: int
    uncaused_pauses: tuple[UncausedPause, ...]


def compute_booking_quality(
    orders: Iterable[BookingQualityOrder],
    manual_pauses: Iterable[UncausedPause | None],
    *,
    period_start: datetime,
    period_end: datetime,
    now: datetime,
    windows_for: Callable[[int | None, datetime, datetime], Sequence[Window]],
) -> BookingQuality:
    """The findings for the period [period_start, period_end). `manual_pauses`
    holds one entry per manual pause in the period, None for one with a
    cause. `windows_for(machine_id, start, end)` gives the working windows
    of the order's machine, or of the default calendar for an order without
    one, between start and end."""
    orders = list(orders)
    pauses = list(manual_pauses)
    outside: list[OutsideWorkingTimeFinding] = []
    missing: list[MissingAssessmentFinding] = []
    final_completions = 0
    for order in orders:
        spans = _within(derive_work_spans(order.booked, until=now), period_start, period_end)
        if spans:
            clipped = clip_to_windows(
                spans, windows_for(order.machine_id, spans[0].start, spans[-1].end)
            )
            if clipped.outside_minutes >= OUTSIDE_WORKING_TIME_TOLERANCE_MINUTES:
                outside.append(
                    OutsideWorkingTimeFinding(
                        order_id=order.order_id,
                        production_order_number=order.production_order_number,
                        lot_id=order.lot_id,
                        lot_number=order.lot_number,
                        machine_id=order.machine_id,
                        booked_minutes=round(sum(s.minutes for s in spans)),
                        outside_minutes=round(clipped.outside_minutes),
                    )
                )
        completed_at = order.booked.actual_end
        if (
            order.completed
            and completed_at is not None
            and (period_start <= as_utc(completed_at) < period_end)
        ):
            final_completions += 1
            if not order.has_assessment:
                missing.append(
                    MissingAssessmentFinding(
                        order_id=order.order_id,
                        production_order_number=order.production_order_number,
                        lot_id=order.lot_id,
                        lot_number=order.lot_number,
                        machine_id=order.machine_id,
                        completed_at=completed_at,
                    )
                )
    return BookingQuality(
        orders_with_bookings=len(orders),
        outside_working_time=tuple(sorted(outside, key=lambda f: -f.outside_minutes)),
        final_completions=final_completions,
        missing_assessments=tuple(sorted(missing, key=lambda f: as_utc(f.completed_at))),
        manual_pauses=len(pauses),
        uncaused_pauses=tuple(
            sorted((p for p in pauses if p is not None), key=lambda p: as_utc(p.paused_at))
        ),
    )


def _within(spans: Iterable[WorkSpan], start: datetime, end: datetime) -> list[WorkSpan]:
    """The parts of `spans` inside [start, end)."""
    result = []
    for span in spans:
        piece_start, piece_end = max(span.start, start), min(span.end, end)
        if piece_end > piece_start:
            result.append(WorkSpan(piece_start, piece_end, span.operator_id))
    return result


@dataclass(frozen=True)
class OutsideShiftFinding:
    order_id: int
    production_order_number: str
    lot_id: int
    lot_number: str
    machine_id: int | None
    operator_id: int
    booked_minutes: int
    outside_minutes: int


@dataclass(frozen=True)
class AbsentDayFinding:
    order_id: int
    production_order_number: str
    lot_id: int
    lot_number: str
    machine_id: int | None
    operator_id: int
    day: date
    booked_minutes: int


@dataclass(frozen=True)
class OperatorPresence:
    """`shift_windows_for(operator_id, start, end)` gives the windows of the
    shift the operator worked between start and end, None without a shift."""

    shift_windows_for: Callable[[int, datetime, datetime], Sequence[Window] | None]
    absent_days: Mapping[int, frozenset[date]]
    zone: tzinfo


@dataclass(frozen=True)
class PresenceFindings:
    outside_shift: tuple[OutsideShiftFinding, ...]
    absent_day_bookings: tuple[AbsentDayFinding, ...]


def compute_presence_findings(
    orders: Iterable[BookingQualityOrder],
    *,
    period_start: datetime,
    period_end: datetime,
    now: datetime,
    presence: OperatorPresence,
) -> PresenceFindings:
    """The capacity checks for the period [period_start, period_end), per
    order and operator."""
    outside: list[OutsideShiftFinding] = []
    absent: list[AbsentDayFinding] = []
    for order in orders:
        spans = _within(derive_work_spans(order.booked, until=now), period_start, period_end)
        by_operator: dict[int, list[WorkSpan]] = {}
        for span in spans:
            if span.operator_id is not None:
                by_operator.setdefault(span.operator_id, []).append(span)
        for operator_id, own in by_operator.items():
            outside.extend(_outside_shift(order, operator_id, own, presence))
            absent.extend(_on_absent_days(order, operator_id, own, presence))
    return PresenceFindings(
        outside_shift=tuple(sorted(outside, key=lambda f: -f.outside_minutes)),
        absent_day_bookings=tuple(sorted(absent, key=lambda f: (f.day, f.order_id))),
    )


def _outside_shift(
    order: BookingQualityOrder, operator_id: int, spans: list[WorkSpan], presence: OperatorPresence
) -> list[OutsideShiftFinding]:
    windows = presence.shift_windows_for(operator_id, spans[0].start, spans[-1].end)
    if windows is None:
        return []
    clipped = clip_to_windows(spans, windows)
    if clipped.outside_minutes < OUTSIDE_WORKING_TIME_TOLERANCE_MINUTES:
        return []
    return [
        OutsideShiftFinding(
            order_id=order.order_id,
            production_order_number=order.production_order_number,
            lot_id=order.lot_id,
            lot_number=order.lot_number,
            machine_id=order.machine_id,
            operator_id=operator_id,
            booked_minutes=round(sum(s.minutes for s in spans)),
            outside_minutes=round(clipped.outside_minutes),
        )
    ]


def _on_absent_days(
    order: BookingQualityOrder, operator_id: int, spans: list[WorkSpan], presence: OperatorPresence
) -> list[AbsentDayFinding]:
    days = presence.absent_days.get(operator_id, frozenset())
    if not days:
        return []
    minutes = _minutes_by_day(spans, presence.zone)
    return [
        AbsentDayFinding(
            order_id=order.order_id,
            production_order_number=order.production_order_number,
            lot_id=order.lot_id,
            lot_number=order.lot_number,
            machine_id=order.machine_id,
            operator_id=operator_id,
            day=day,
            booked_minutes=round(minutes[day]),
        )
        for day in sorted(minutes)
        if day in days and minutes[day] >= 1
    ]


def _minutes_by_day(spans: Iterable[WorkSpan], zone: tzinfo) -> dict[date, float]:
    """The booked minutes per local day, a span over midnight split there."""
    minutes: dict[date, float] = {}
    for span in spans:
        start = span.start.astimezone(zone)
        end = span.end.astimezone(zone)
        while start < end:
            midnight = datetime.combine(start.date() + timedelta(days=1), datetime.min.time(), zone)
            piece_end = min(end, midnight)
            minutes[start.date()] = (
                minutes.get(start.date(), 0.0) + (piece_end - start).total_seconds() / 60
            )
            start = piece_end
    return minutes
