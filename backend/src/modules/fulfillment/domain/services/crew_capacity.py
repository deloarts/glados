"""
People's minutes against the work that needs them, the crew load. No I/O.

A person's bucket on a day is their shift's minutes that day times their
plannable share, capped by their daily maximum, less a part-day absence; a
full-day absence, a holiday or no shift that day leaves nothing. The shift
of a day is the default shift unless a shift exception of the person changes
it, which their calendar carries as a per-date exception.

A step needs people for its setup in full and for its attended processing
times the tending load of its machine; unattended processing needs nobody.
All of that times the people the step's method needs at once. A step draws
on the crews of its method, so its minutes count in every crew qualified
for it: a crew row is an upper bound on both sides, since a person in two
crews counts in both, and only the shop row, all demand against all
people once, is exact.

The minutes of an order are spread evenly over the working time the walk
dated it in, and each piece of that time belongs to the shifts it falls
into, split evenly where shifts overlap, or to no shift at all.
"""

from collections.abc import Iterable
from collections.abc import Mapping
from dataclasses import dataclass
from dataclasses import field
from dataclasses import replace
from datetime import date
from datetime import datetime
from datetime import timedelta
from datetime import tzinfo
from itertools import pairwise

from src.modules.fulfillment.domain.services.scheduling.machine_calendar import MachineCalendar

type Window = tuple[datetime, datetime]
# A day's absence of a person: the minutes, or None for the whole day.
type Absences = Mapping[tuple[int, date], int | None]

FOUR_WEEKS = 28


@dataclass(frozen=True)
class PersonCapacity:
    user_id: int
    shift_id: int | None
    # The default shift's calendar, the plant holidays included, with the
    # person's shift exceptions as per-date exceptions. A person without a
    # default shift who has exception days gets a calendar without weekly
    # hours that holds only those days.
    shift_calendar: MachineCalendar | None
    max_daily_minutes: int | None
    # Percent.
    plannable_share: float


def bucket_minutes(person: PersonCapacity, day: date, absences: Absences) -> float:
    """The minutes planning may count on the person that day."""
    if person.shift_calendar is None:
        return 0.0
    key = (person.user_id, day)
    if key in absences and absences[key] is None:
        return 0.0
    minutes = person.shift_calendar.minutes_available_on(day) * person.plannable_share / 100
    if person.max_daily_minutes is not None:
        minutes = min(minutes, float(person.max_daily_minutes))
    return max(0.0, minutes - (absences.get(key) or 0))


@dataclass(frozen=True)
class StepDemand:
    fabrication_method_id: int | None
    inspection_method_id: int | None
    setup_minutes: float
    processing_minutes: float
    # Percent, resolved from the step, the machine's default or zero.
    unattended_share: float
    # Percent, the machine's; a step without a machine binds a whole person.
    tending_load: float
    persons_required: int

    @property
    def people_minutes(self) -> float:
        attended = self.processing_minutes * (1 - self.unattended_share / 100)
        return (self.setup_minutes + attended * self.tending_load / 100) * self.persons_required


@dataclass(frozen=True)
class OrderDemand:
    order_id: int
    # The working time the walk dated the order in, cut to what lies ahead.
    windows: tuple[Window, ...]
    steps: tuple[StepDemand, ...]


@dataclass(frozen=True)
class CrewDefinition:
    crew_id: int
    member_ids: frozenset[int]
    fabrication_method_ids: frozenset[int]
    inspection_method_ids: frozenset[int]

    def qualified_for(self, step: StepDemand) -> bool:
        if step.inspection_method_id is not None:
            return step.inspection_method_id in self.inspection_method_ids
        return step.fabrication_method_id in self.fabrication_method_ids


@dataclass
class LoadCell:
    demand: float = 0.0
    available: float = 0.0


@dataclass
class CrewLoadRows:
    """One crew: per shift (None for time outside every shift) and week."""

    by_shift: dict[int | None, dict[date, LoadCell]] = field(default_factory=dict)
    # From today over four weeks, whatever range the board shows.
    four_weeks: LoadCell = field(default_factory=LoadCell)

    def cell(self, shift_id: int | None, week: date) -> LoadCell:
        return self.by_shift.setdefault(shift_id, {}).setdefault(week, LoadCell())


@dataclass
class CrewLoad:
    weeks: list[date]
    crews: dict[int, CrewLoadRows]
    shop: dict[date, LoadCell]
    shop_four_weeks: LoadCell
    # Demand of steps whose method no crew is qualified for, per week.
    uncovered: dict[date, float]
    people_without_shift: list[int]


def week_of(day: date) -> date:
    return day - timedelta(days=day.weekday())


def _days(first: date, last: date) -> list[date]:
    return [first + timedelta(days=i) for i in range((last - first).days + 1)]


def _minutes(window: Window) -> float:
    return (window[1] - window[0]).total_seconds() / 60


def _overlap(a: Window, b: Window) -> float:
    start, end = max(a[0], b[0]), min(a[1], b[1])
    return max(0.0, (end - start).total_seconds() / 60)


def _shift_pieces(
    piece: Window, shift_windows: Mapping[int, Iterable[Window]]
) -> list[tuple[int | None, float]]:
    """The minutes of `piece` per shift, overlapping shifts sharing evenly,
    and the rest under None."""
    clipped = {
        shift_id: [
            (max(w[0], piece[0]), min(w[1], piece[1])) for w in windows if _overlap(w, piece) > 0
        ]
        for shift_id, windows in shift_windows.items()
    }
    points = sorted({piece[0], piece[1]} | {p for ws in clipped.values() for w in ws for p in w})
    shares: list[tuple[int | None, float]] = []
    for start, end in pairwise(points):
        minutes = (end - start).total_seconds() / 60
        middle = start + (end - start) / 2
        covering = [s for s, ws in clipped.items() if any(a <= middle < b for a, b in ws)]
        if not covering:
            shares.append((None, minutes))
        else:
            shares.extend((s, minutes / len(covering)) for s in covering)
    return shares


@dataclass(frozen=True)
class CrewLoadInput:
    crews: list[CrewDefinition]
    people: list[PersonCapacity]
    absences: Absences
    orders: list[OrderDemand]
    # The tenant's zone, whose days the rows count, and today in it.
    zone: tzinfo
    zone_today: date
    # The days the weekly rows cover, both included.
    range_first: date
    range_last: date
    # The plain calendar of each shift the rows split the demand by, the
    # default shifts and the shifts the exceptions name, without anybody's
    # exceptions. None takes them from the people's calendars, which is
    # right only while nobody has a shift exception.
    shift_calendars: Mapping[int, MachineCalendar] | None = None
    # The shift a person works on a day a shift exception names, by user id
    # and day. Every other day the person works their default shift.
    shift_days: Mapping[tuple[int, date], int] = field(default_factory=dict)


def compute_crew_load(data: CrewLoadInput) -> CrewLoad:
    weeks = sorted(
        {week_of(d) for d in _days(max(data.range_first, data.zone_today), data.range_last)}
    )
    horizon_last = data.zone_today + timedelta(days=FOUR_WEEKS - 1)
    load = CrewLoad(
        weeks=weeks,
        crews={c.crew_id: CrewLoadRows() for c in data.crews},
        shop={w: LoadCell() for w in weeks},
        shop_four_weeks=LoadCell(),
        uncovered={w: 0.0 for w in weeks},
        people_without_shift=sorted(p.user_id for p in data.people if p.shift_id is None),
    )
    _add_available(load, data, horizon_last)
    _add_demand(load, data, horizon_last)
    return load


def _counts(day: date, data: CrewLoadInput, horizon_last: date) -> tuple[bool, bool]:
    """Whether a day counts in the weekly rows and in the four weeks."""
    in_range = data.range_first <= day <= data.range_last and day >= data.zone_today
    return in_range, data.zone_today <= day <= horizon_last


def _add_available(load: CrewLoad, data: CrewLoadInput, horizon_last: date) -> None:
    first = min(data.range_first, data.zone_today)
    last = max(data.range_last, horizon_last)
    for day in _days(first, last):
        in_range, in_horizon = _counts(day, data, horizon_last)
        if in_range or in_horizon:
            minutes = {p.user_id: bucket_minutes(p, day, data.absences) for p in data.people}
            _add_day_available(load, data, minutes, day, in_range, in_horizon)


def _add_day_available(
    load: CrewLoad,
    data: CrewLoadInput,
    minutes: dict[int, float],
    day: date,
    in_range: bool,
    in_horizon: bool,
) -> None:
    # A person's minutes count in the row of the shift they work that day.
    shift_of = {p.user_id: data.shift_days.get((p.user_id, day), p.shift_id) for p in data.people}
    week = week_of(day)
    if in_range:
        load.shop[week].available += sum(minutes.values())
    if in_horizon:
        load.shop_four_weeks.available += sum(minutes.values())
    for crew in data.crews:
        rows = load.crews[crew.crew_id]
        for user_id in crew.member_ids & minutes.keys():
            # A member without a shift adds nothing, and no empty row.
            if in_range and shift_of[user_id] is not None:
                rows.cell(shift_of[user_id], week).available += minutes[user_id]
            if in_horizon:
                rows.four_weeks.available += minutes[user_id]


class _WorkedShifts:
    """The windows of the shifts worked on a day, which split the demand into
    rows: every default shift, and the shifts the exceptions name for that
    day. A named shift opens a plant holiday for the people who work it, so
    on its days it counts without the holidays."""

    def __init__(self, data: CrewLoadInput, calendars: Mapping[int, MachineCalendar]) -> None:
        self._calendars = calendars
        self._defaults = {p.shift_id for p in data.people if p.shift_id is not None}
        self._named: dict[date, set[int]] = {}
        for (_user_id, day), shift_id in data.shift_days.items():
            self._named.setdefault(day, set()).add(shift_id)
        self._opened: dict[int, MachineCalendar] = {}

    def windows_on(self, day: date) -> dict[int, tuple[Window, ...]]:
        named = self._named.get(day, set())
        windows: dict[int, tuple[Window, ...]] = {}
        for shift_id, calendar in self._calendars.items():
            if shift_id in named:
                windows[shift_id] = self._open(shift_id, calendar).windows_on(day)
            elif shift_id in self._defaults:
                windows[shift_id] = calendar.windows_on(day)
        return windows

    def _open(self, shift_id: int, calendar: MachineCalendar) -> MachineCalendar:
        if shift_id not in self._opened:
            self._opened[shift_id] = replace(calendar, holidays=frozenset())
        return self._opened[shift_id]


def _add_demand(load: CrewLoad, data: CrewLoadInput, horizon_last: date) -> None:
    shift_calendars: Mapping[int, MachineCalendar] = (
        data.shift_calendars
        if data.shift_calendars is not None
        else {
            p.shift_id: p.shift_calendar
            for p in data.people
            if p.shift_id is not None and p.shift_calendar is not None
        }
    )
    worked = _WorkedShifts(data, shift_calendars)
    for order in data.orders:
        span = sum(_minutes(w) for w in order.windows)
        if span <= 0:
            continue
        for window in order.windows:
            day = window[0].astimezone(data.zone).date()
            in_range, in_horizon = _counts(day, data, horizon_last)
            if not (in_range or in_horizon):
                continue
            shift_windows = worked.windows_on(day)
            for shift_id, minutes in _shift_pieces(window, shift_windows):
                _book(
                    load, data, order, shift_id, week_of(day), minutes / span, in_range, in_horizon
                )


def _book(
    load: CrewLoad,
    data: CrewLoadInput,
    order: OrderDemand,
    shift_id: int | None,
    week: date,
    fraction: float,
    in_range: bool,
    in_horizon: bool,
) -> None:
    for step in order.steps:
        minutes = step.people_minutes * fraction
        crews = [c for c in data.crews if c.qualified_for(step)]
        if in_range:
            load.shop[week].demand += minutes
            if not crews:
                load.uncovered[week] += minutes
        if in_horizon:
            load.shop_four_weeks.demand += minutes
        for crew in crews:
            rows = load.crews[crew.crew_id]
            if in_range:
                rows.cell(shift_id, week).demand += minutes
            if in_horizon:
                rows.four_weeks.demand += minutes
