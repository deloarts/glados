"""People's minutes in the constructive engine: who may work a step, how
many minutes each person still has on a day, and the phases of an order
placed against both its machine's working time and those minutes.

A person's day is a bucket (crew_capacity.bucket_minutes, so the board's
crew load and the engine count a bucket alike), and every phase that needs
people draws from the buckets of the people qualified for its step while
they are on shift. An order's steps become phases in step order: the setup,
which binds each of its people in full, the attended processing, which binds
them by the machine's tending load, and the unattended processing, which
binds nobody and runs in the machine's working time together with its
unattended hours. A step's people are the members of the crews of its
method, drawn in a fixed order: the person in the fewest crews first, ties
by user id. A step that needs two people draws its minutes from two
distinct people at once.

A phase runs only while its machine works and enough of its people are on
shift with minutes left; otherwise it waits, and its machine waits with it,
since the repair mode keeps every machine's sequence. A phase whose people
have no minutes within a search horizon leaves its order undated. A method
no crew is qualified for draws nothing, and its phases run as the walk
places them.

Windows the engine keeps (running or pinned) are not placed but
accounted: their phases are laid over the window, the minutes their people
have are drawn, and what they lack is overload. The walk's windows are
accounted the same way, so both schedulers' people figures read alike.
"""

from collections.abc import Iterator
from collections.abc import Mapping
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from datetime import datetime
from datetime import timedelta
from datetime import tzinfo
from itertools import pairwise
from math import floor
from typing import Literal

from src.modules.fulfillment.domain.errors import NoWorkingTimeError
from src.modules.fulfillment.domain.services.crew_capacity import CrewDefinition
from src.modules.fulfillment.domain.services.crew_capacity import PersonCapacity
from src.modules.fulfillment.domain.services.crew_capacity import bucket_minutes
from src.modules.fulfillment.domain.services.scheduling._shared import day_of
from src.modules.fulfillment.domain.services.scheduling.engine.planning import EnginePlanning
from src.modules.fulfillment.domain.services.scheduling.engine.planning import MachinePlanningRow
from src.modules.fulfillment.domain.services.scheduling.engine.planning import StepTimes
from src.modules.fulfillment.domain.services.scheduling.machine_calendar import MachineCalendar
from src.modules.fulfillment.domain.services.scheduling.machine_calendar import place
from src.modules.fulfillment.domain.value_objects.schedule_conflict import ScheduleConflictReason
from src.modules.fulfillment.domain.value_objects.work_interval import WorkInterval
from src.shared_kernel.domain.services.clock import as_utc

# The engine's own flags, beside the placement rules' conflicts.
CREW_OVERLOAD = ScheduleConflictReason.CREW_OVERLOAD.value
NO_CREW_HOURS = ScheduleConflictReason.NO_CREW_HOURS.value

# A phase gives up after this many of its machine's working days in a row
# without a minute of its people.
SEARCH_WORKING_DAYS = 60

# Minutes below this count as nothing, against float remainders.
_EPSILON = 1e-6
_A_DAY = timedelta(days=1)

# A step without a machine binds a whole person while it runs.
_FULL = 100.0

type PhaseKind = Literal["setup", "attended", "unattended"]


@dataclass(frozen=True)
class Draw:
    user_id: int
    # The day of the bucket, the day the person's shift window starts.
    day: date
    minutes: float


@dataclass(frozen=True)
class Piece:
    """A stretch of a phase's time and the people working it."""

    start: datetime
    end: datetime
    user_ids: tuple[int, ...] = ()


@dataclass(frozen=True)
class PhaseSpec:
    """A phase before it is placed. `rate` is the minutes each of its
    `persons` people spends per minute of the phase; a phase with no rate,
    no persons or nobody qualified draws nothing."""

    kind: PhaseKind
    step_index: int
    minutes: int
    rate: float
    persons: int
    qualified: tuple[int, ...]

    @property
    def draws_people(self) -> bool:
        return (
            self.kind != "unattended"
            and self.minutes > 0
            and self.rate > 0
            and self.persons > 0
            and bool(self.qualified)
        )


@dataclass(frozen=True)
class PlacedPhase:
    spec: PhaseSpec
    start: datetime
    end: datetime
    pieces: tuple[Piece, ...]


@dataclass(frozen=True)
class OrderPeople:
    """One order's phases and what its people drew. `machine_id` names the
    calendar the phases ran on, None for manual work. `overload_minutes`
    is what a kept or accounted window needed beyond the buckets; `waited`
    says a placed phase waited for people."""

    order_id: int
    machine_id: int | None
    kept: bool
    phases: tuple[PlacedPhase, ...]
    draws: tuple[Draw, ...]
    overload_minutes: float = 0.0
    waited: bool = False


@dataclass(frozen=True)
class PeopleRecord:
    """Every order the people part placed or accounted, and the orders a
    phase left undated for lack of people's minutes."""

    orders: Mapping[int, OrderPeople]
    no_crew_hours: frozenset[int]


class NoCrewHoursError(Exception):
    """A phase found no minutes of its people within the search horizon."""


class Ledger:
    """The minutes each person has drawn per day. A child ledger reads its
    parent and keeps its own draws apart until they are committed, so a
    trial placement can be thrown away."""

    def __init__(self, people: "PeopleSource", parent: "Ledger | None" = None) -> None:
        self._people = people
        self._parent = parent
        self._used: dict[tuple[int, date], float] = {}

    def used(self, user_id: int, day: date) -> float:
        own = self._used.get((user_id, day), 0.0)
        return own + (self._parent.used(user_id, day) if self._parent is not None else 0.0)

    def left(self, user_id: int, day: date) -> float:
        return self._people.bucket(user_id, day) - self.used(user_id, day)

    def draw(self, user_id: int, day: date, minutes: float) -> None:
        if minutes > 0:
            key = (user_id, day)
            self._used[key] = self._used.get(key, 0.0) + minutes

    def drawn(self) -> tuple[Draw, ...]:
        """This ledger's own draws, by person and day."""
        return tuple(
            Draw(user_id, day, minutes) for (user_id, day), minutes in sorted(self._used.items())
        )

    def child(self) -> "Ledger":
        return Ledger(self._people, self)

    def commit(self) -> None:
        """Adds this ledger's draws to its parent's."""
        assert self._parent is not None
        for (user_id, day), minutes in sorted(self._used.items()):
            self._parent.draw(user_id, day, minutes)
        self._used.clear()


class PeopleSource:
    """The people, crews and absences of a snapshot, with each person's
    bucket per day computed once, in whole minutes."""

    def __init__(self, planning: EnginePlanning) -> None:
        self._people: dict[int, PersonCapacity] = {p.user_id: p for p in planning.people}
        self._crews: tuple[CrewDefinition, ...] = tuple(
            sorted(planning.crews, key=lambda c: c.crew_id)
        )
        self._absences = planning.absences
        crew_count: dict[int, int] = {}
        for crew in self._crews:
            for user_id in crew.member_ids:
                crew_count[user_id] = crew_count.get(user_id, 0) + 1
        self._crew_count = crew_count
        self._buckets: dict[tuple[int, date], float] = {}
        self._qualified: dict[tuple[int | None, int | None], tuple[int, ...]] = {}

    def bucket(self, user_id: int, day: date) -> float:
        key = (user_id, day)
        cached = self._buckets.get(key)
        if cached is None:
            person = self._people.get(user_id)
            cached = (
                float(floor(bucket_minutes(person, day, self._absences) + _EPSILON))
                if person is not None
                else 0.0
            )
            self._buckets[key] = cached
        return cached

    def qualified(self, step: StepTimes) -> tuple[int, ...]:
        """The people who may work the step, in draw order: fewest crews
        first, ties by user id. Empty when no crew is qualified."""
        key = (step.fabrication_method_id, step.inspection_method_id)
        cached = self._qualified.get(key)
        if cached is None:
            members: set[int] = set()
            for crew in self._crews:
                if _crew_qualified(crew, step):
                    members |= crew.member_ids
            cached = tuple(sorted(members, key=lambda u: (self._crew_count.get(u, 0), u)))
            self._qualified[key] = cached
        return cached

    def is_qualified(self, user_id: int, step: StepTimes) -> bool:
        return user_id in self.qualified(step)

    def shift_windows(
        self, user_id: int, first_day: date, last_day: date
    ) -> Iterator[tuple[datetime, datetime, date]]:
        """The person's shift windows that start on the days from
        `first_day` to `last_day`, each with its day."""
        person = self._people.get(user_id)
        if person is None or person.shift_calendar is None:
            return
        day = first_day
        while day <= last_day:
            for start, end in person.shift_calendar.windows_on(day):
                yield start, end, day
            day += timedelta(days=1)

    @property
    def has_people(self) -> bool:
        return bool(self._crews) and bool(self._people)


def _crew_qualified(crew: CrewDefinition, step: StepTimes) -> bool:
    if step.inspection_method_id is not None:
        return step.inspection_method_id in crew.inspection_method_ids
    return step.fabrication_method_id in crew.fabrication_method_ids


# ── the phases of an order ──────────────────────────────────────────────


def phase_specs(
    steps: Sequence[StepTimes],
    machine: MachinePlanningRow | None,
    people: PeopleSource,
    *,
    stretch: bool,
) -> tuple[PhaseSpec, ...]:
    """The phases of an order's steps in step order. A step without its own
    unattended share takes its machine's default; work without a machine
    has no unattended part and binds whole people. With `stretch`, each
    phase takes its minutes divided by the machine's plannable share."""
    tending = machine.tending_load if machine is not None else _FULL
    default_unattended = machine.default_unattended_share if machine is not None else 0.0
    share = machine.plannable_share if machine is not None and stretch else _FULL
    specs: list[PhaseSpec] = []
    for index, step in enumerate(steps):
        unattended_share = (
            step.unattended_share if step.unattended_share is not None else default_unattended
        )
        if machine is None:
            unattended_share = 0.0
        unattended = round(step.processing_minutes * min(max(unattended_share, 0.0), 100.0) / 100)
        attended = step.processing_minutes - unattended
        qualified = people.qualified(step)
        persons = max(step.persons_required, 0)
        specs.extend(
            (
                PhaseSpec(
                    "setup", index, _stretched(step.setup_minutes, share), 1.0, persons, qualified
                ),
                PhaseSpec(
                    "attended",
                    index,
                    _stretched(attended, share),
                    tending / 100,
                    persons,
                    qualified,
                ),
                PhaseSpec("unattended", index, _stretched(unattended, share), 0.0, 0, ()),
            )
        )
    return tuple(specs)


def _stretched(minutes: int, share: float) -> int:
    if share <= 0 or share >= _FULL:
        return minutes
    return round(minutes * _FULL / share)


def with_unattended_hours(
    calendar: MachineCalendar, unattended: Mapping[int, Sequence[WorkInterval]]
) -> MachineCalendar:
    """The machine's calendar together with its unattended hours on every
    day of the week, a weekday without hours included, since a machine may run
    alone over the weekend. An exception day the calendar closes stays closed,
    and holidays and blocked spans are included as they are. Without
    unattended hours it is the calendar itself."""
    if not any(unattended.get(day) for day in range(7)):
        return calendar
    weekly = {
        day: _union(calendar.weekly.get(day, ()), unattended.get(day, ())) for day in range(7)
    }
    exceptions = {
        day: _union(hours, unattended.get(day.weekday(), ())) if hours else ()
        for day, hours in calendar.exceptions.items()
    }
    return MachineCalendar(
        weekly=weekly,
        exceptions=exceptions,
        zone=calendar.zone,
        holidays=calendar.holidays,
        blocked=calendar.blocked,
    )


def _union(
    first: Sequence[WorkInterval], second: Sequence[WorkInterval]
) -> tuple[WorkInterval, ...]:
    """Both days' intervals in start order; the calendar merges the windows
    that touch or overlap when it walks them."""
    return tuple(sorted({*first, *second}, key=lambda i: (i.start_minute, i.minutes)))


# ── placing ──────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class PhasedPlacement:
    start: datetime
    end: datetime
    phases: tuple[PlacedPhase, ...]
    waited: bool


def place_phases(
    start: datetime,
    specs: Sequence[PhaseSpec],
    calendar: MachineCalendar,
    unattended_calendar: MachineCalendar,
    people: PeopleSource,
    ledger: Ledger,
) -> PhasedPlacement:
    """Places the phases one after another from `start`, a working moment,
    drawing people's minutes into `ledger`. Raises NoCrewHoursError when a
    phase finds no minutes of its people within the search horizon."""
    moment = as_utc(start)
    first: datetime | None = None
    waited = False
    placed: list[PlacedPhase] = []
    for spec in specs:
        if spec.minutes <= 0:
            continue
        if spec.kind == "unattended":
            phase_start, phase_end = place(moment, spec.minutes, unattended_calendar)
            pieces: tuple[Piece, ...] = (Piece(phase_start, phase_end),)
        elif not spec.draws_people:
            phase_start, phase_end = place(moment, spec.minutes, calendar)
            pieces = (Piece(phase_start, phase_end),)
        else:
            phase_start, phase_end, pieces, phase_waited = _people_phase(
                moment, spec, calendar, people, ledger
            )
            waited = waited or phase_waited
        placed.append(PlacedPhase(spec, phase_start, phase_end, pieces))
        first = first or phase_start
        moment = phase_end
    if first is None:
        return PhasedPlacement(moment, moment, (), False)
    return PhasedPlacement(first, moment, tuple(placed), waited)


def _people_phase(
    moment: datetime,
    spec: PhaseSpec,
    calendar: MachineCalendar,
    people: PeopleSource,
    ledger: Ledger,
) -> tuple[datetime, datetime, tuple[Piece, ...], bool]:
    """One phase that needs people, in the machine's working time while
    enough of its people are on shift with minutes left. The arithmetic
    follows machine_calendar.place, so a phase whose people never run short
    ends exactly where place would end it."""
    return _PeoplePhase(spec, people, ledger, calendar.zone).run(moment, calendar)


class _PeoplePhase:
    def __init__(self, spec: PhaseSpec, people: PeopleSource, ledger: Ledger, zone: tzinfo) -> None:
        self._spec = spec
        self._people = people
        self._ledger = ledger
        self._zone = zone
        self._remaining = float(spec.minutes)
        self._pieces: list[Piece] = []
        self._waited = False
        # Working days of the machine in a row on which nobody drew.
        self._idle_days = 0
        self._day: date | None = None
        self._drew_today = False

    def run(
        self, moment: datetime, calendar: MachineCalendar
    ) -> tuple[datetime, datetime, tuple[Piece, ...], bool]:
        try:
            return self._run(moment, calendar)
        except NoWorkingTimeError as error:
            # The machine itself has no working time left in its calendar.
            raise NoCrewHoursError from error

    def _run(
        self, moment: datetime, calendar: MachineCalendar
    ) -> tuple[datetime, datetime, tuple[Piece, ...], bool]:
        for window_start, window_end in calendar.windows_from(moment):
            start = max(window_start, moment)
            self._enter_day(day_of(start, self._zone))
            for piece_start, piece_end, present in _presence(
                start, window_end, self._spec, self._people, self._zone
            ):
                # A shift, over midnight or not, is one working day. Only a
                # window that goes on for longer, up to that of a machine
                # which never pauses, is counted day by day.
                if piece_start - start >= _A_DAY:
                    self._enter_day(day_of(piece_start, self._zone))
                self._work(piece_start, piece_end, present)
                if self._remaining <= _EPSILON:
                    pieces = tuple(self._pieces)
                    return pieces[0].start, pieces[-1].end, pieces, self._waited
        raise AssertionError("windows_from raises rather than running out")

    def _enter_day(self, day: date) -> None:
        """Counts the machine's working days without a draw and gives up
        after the search horizon."""
        if day == self._day:
            return
        if self._day is not None:
            self._idle_days = 0 if self._drew_today else self._idle_days + 1
        if self._idle_days >= SEARCH_WORKING_DAYS:
            raise NoCrewHoursError
        self._day, self._drew_today = day, False

    def _work(
        self, piece_start: datetime, piece_end: datetime, present: tuple[tuple[int, date], ...]
    ) -> None:
        """Works the stretch while enough people on shift have minutes,
        taking the next one in draw order when one runs out."""
        spec, ledger = self._spec, self._ledger
        cursor = piece_start
        while cursor < piece_end and self._remaining > _EPSILON:
            chosen = [key for key in present if ledger.left(*key) > _EPSILON][: spec.persons]
            if len(chosen) < spec.persons:
                self._waited = True
                return
            run = min(ledger.left(*key) / spec.rate for key in chosen)
            end, used = self._advance(cursor, piece_end, run)
            for user_id, bucket_day in chosen:
                ledger.draw(user_id, bucket_day, used * spec.rate)
            self._pieces.append(Piece(cursor, end, tuple(user_id for user_id, _ in chosen)))
            self._drew_today = True
            self._remaining -= used
            cursor = end

    def _advance(self, cursor: datetime, piece_end: datetime, run: float) -> tuple[datetime, float]:
        """Where working on from `cursor` stops, and the minutes it took:
        at the phase's end, where the first chosen person runs out, or at
        the stretch's end."""
        remaining = self._remaining
        available = (piece_end - cursor).total_seconds() / 60
        if remaining <= available and remaining <= run + _EPSILON:
            return cursor + timedelta(minutes=remaining), remaining
        if run < available:
            return cursor + timedelta(minutes=run), run
        return piece_end, available


def _presence(
    start: datetime,
    end: datetime,
    spec: PhaseSpec,
    people: PeopleSource,
    zone: tzinfo,
) -> Iterator[tuple[datetime, datetime, tuple[tuple[int, date], ...]]]:
    """The stretch from `start` to `end` cut where the qualified people's
    shifts begin or end, each part with the people on shift in it, in draw
    order, each with the day of the shift window that covers it."""
    first_day = day_of(start, zone) - timedelta(days=1)
    last_day = day_of(end, zone)
    spans: list[tuple[datetime, datetime, int, date]] = []
    for user_id in spec.qualified:
        for shift_start, shift_end, day in people.shift_windows(user_id, first_day, last_day):
            if shift_start < end and shift_end > start:
                spans.append((max(shift_start, start), min(shift_end, end), user_id, day))
    points = sorted({start, end, *(s[0] for s in spans), *(s[1] for s in spans)})
    rank = {user_id: index for index, user_id in enumerate(spec.qualified)}
    for piece_start, piece_end in pairwise(points):
        on_shift: dict[int, date] = {}
        for span_start, span_end, user_id, day in spans:
            if span_start <= piece_start and piece_end <= span_end and user_id not in on_shift:
                on_shift[user_id] = day
        present = tuple(sorted(on_shift.items(), key=lambda item: rank[item[0]]))
        yield piece_start, piece_end, present


# ── accounting a window that is not placed ──────────────────────────────


def account_window(
    order_id: int,
    machine_id: int | None,
    window: tuple[datetime, datetime],
    specs: Sequence[PhaseSpec],
    calendar: MachineCalendar,
    people: PeopleSource,
    ledger: Ledger,
    now: datetime,
    *,
    kept: bool,
) -> OrderPeople:
    """Lays the phases over a window that is already dated, in step order
    across its working time and scaled to fill it, and draws for the part
    from `now` on: every person on shift gives what they have, up to their
    share, and the rest is overload. Nobody's bucket goes below zero."""
    start, end = as_utc(window[0]), as_utc(window[1])
    working = _working_pieces(start, end, calendar)
    total = sum(_minutes(a, b) for a, b in working)
    needed = sum(spec.minutes for spec in specs)
    if total <= _EPSILON or needed <= 0:
        return OrderPeople(order_id, machine_id, kept, (), ())
    scale = total / needed
    account = _Account(people, ledger, as_utc(now), calendar.zone)
    placed: list[PlacedPhase] = []
    pieces_left = list(working)
    for spec in specs:
        span = spec.minutes * scale
        if span <= _EPSILON:
            continue
        taken, pieces_left = _take(pieces_left, span)
        if taken:
            placed.append(account.phase(spec, taken))
    return OrderPeople(
        order_id,
        machine_id,
        kept,
        tuple(placed),
        tuple(account.draws),
        overload_minutes=account.overload,
    )


class _Account:
    """The draws and the overload of one accounted window."""

    def __init__(self, people: PeopleSource, ledger: Ledger, now: datetime, zone: tzinfo) -> None:
        self._people = people
        self._ledger = ledger
        self._now = now
        self._zone = zone
        self.draws: list[Draw] = []
        self.overload = 0.0

    def phase(self, spec: PhaseSpec, taken: list[tuple[datetime, datetime]]) -> PlacedPhase:
        if not spec.draws_people:
            pieces = tuple(Piece(a, b) for a, b in taken)
            return PlacedPhase(spec, taken[0][0], taken[-1][1], pieces)
        worked: list[Piece] = []
        for piece_start, piece_end in taken:
            clipped = max(piece_start, self._now)
            if clipped >= piece_end:
                continue
            for part_start, part_end, present in _presence(
                clipped, piece_end, spec, self._people, self._zone
            ):
                users = self._draw(
                    _minutes(part_start, part_end) * spec.rate, spec.persons, present
                )
                worked.append(Piece(part_start, part_end, users))
        return PlacedPhase(spec, taken[0][0], taken[-1][1], tuple(worked))

    def _draw(
        self, need: float, persons: int, present: tuple[tuple[int, date], ...]
    ) -> tuple[int, ...]:
        """Draws `need` minutes for each of `persons` places from the people
        on shift. Each person fills at most one place at a time; a place
        one person cannot fill is filled on by the next."""
        users: list[int] = []
        short = need * persons
        for user_id, day in present:
            if short <= _EPSILON:
                break
            give = min(need, short, max(self._ledger.left(user_id, day), 0.0))
            if give > _EPSILON:
                self._ledger.draw(user_id, day, give)
                self.draws.append(Draw(user_id, day, give))
                users.append(user_id)
                short -= give
        if short > _EPSILON:
            self.overload += short
        return tuple(users)


def _working_pieces(
    start: datetime, end: datetime, calendar: MachineCalendar
) -> list[tuple[datetime, datetime]]:
    pieces: list[tuple[datetime, datetime]] = []
    for window_start, window_end in calendar.windows_from(start):
        if window_start >= end:
            break
        pieces.append((max(window_start, start), min(window_end, end)))
    return [piece for piece in pieces if piece[0] < piece[1]]


def _take(
    pieces: list[tuple[datetime, datetime]], minutes: float
) -> tuple[list[tuple[datetime, datetime]], list[tuple[datetime, datetime]]]:
    """The first `minutes` of the pieces, and what is left of them."""
    taken: list[tuple[datetime, datetime]] = []
    left = minutes
    for index, (start, end) in enumerate(pieces):
        length = _minutes(start, end)
        if left >= length - _EPSILON:
            taken.append((start, end))
            left -= length
            if left <= _EPSILON:
                return taken, pieces[index + 1 :]
            continue
        cut = start + timedelta(minutes=left)
        taken.append((start, cut))
        return taken, [(cut, end), *pieces[index + 1 :]]
    return taken, []


def _minutes(start: datetime, end: datetime) -> float:
    return (end - start).total_seconds() / 60
