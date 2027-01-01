"""
The crew load of the schedule board: loads the crews, the people, their
shifts, absences and shift exceptions and the machines' planning rows before
the dating, and after it turns the dates into each order's people minutes
and computes the load (crew_capacity.py). It reads the same dates the machine
rows show, so the two never disagree.
"""

from collections.abc import Iterable
from collections.abc import Mapping
from dataclasses import dataclass
from dataclasses import field
from datetime import date
from datetime import datetime
from datetime import timedelta
from datetime import tzinfo

from src.modules.fulfillment.application.dto.production_schedule_dto import CrewLoadCrewResult
from src.modules.fulfillment.application.dto.production_schedule_dto import CrewLoadResult
from src.modules.fulfillment.application.dto.production_schedule_dto import CrewLoadShiftRowResult
from src.modules.fulfillment.application.dto.production_schedule_dto import CrewLoadWeekResult
from src.modules.fulfillment.domain.entities.crew import Crew
from src.modules.fulfillment.domain.entities.lot_step import LotStep
from src.modules.fulfillment.domain.entities.machine_planning import MachinePlanning
from src.modules.fulfillment.domain.entities.person_planning import PersonAbsence
from src.modules.fulfillment.domain.entities.person_planning import PersonPlanning
from src.modules.fulfillment.domain.entities.person_planning import PersonShiftException
from src.modules.fulfillment.domain.entities.production_lot import ProductionLot
from src.modules.fulfillment.domain.entities.production_order import ProductionOrder
from src.modules.fulfillment.domain.entities.shift import Shift
from src.modules.fulfillment.domain.services.crew_capacity import FOUR_WEEKS
from src.modules.fulfillment.domain.services.crew_capacity import CrewDefinition
from src.modules.fulfillment.domain.services.crew_capacity import CrewLoad
from src.modules.fulfillment.domain.services.crew_capacity import CrewLoadInput
from src.modules.fulfillment.domain.services.crew_capacity import LoadCell
from src.modules.fulfillment.domain.services.crew_capacity import OrderDemand
from src.modules.fulfillment.domain.services.crew_capacity import PersonCapacity
from src.modules.fulfillment.domain.services.crew_capacity import StepDemand
from src.modules.fulfillment.domain.services.crew_capacity import compute_crew_load
from src.modules.fulfillment.domain.services.production_order_rules import (
    resolve_effective_per_piece_minutes,
)
from src.modules.fulfillment.domain.services.scheduling import ScheduledOrder
from src.modules.fulfillment.domain.services.scheduling.machine_calendar import MachineCalendar
from src.modules.fulfillment.domain.services.scheduling.machine_calendar import (
    build_machine_calendar,
)
from src.modules.fulfillment.domain.value_objects.work_interval import MINUTES_PER_DAY
from src.modules.fulfillment.domain.value_objects.work_interval import WorkInterval
from src.modules.fulfillment.domain.value_objects.work_interval import day_intervals
from src.modules.fulfillment.ports.outbound.repositories.crew_repository import ICrewRepository
from src.modules.fulfillment.ports.outbound.repositories.crew_repository import IShiftRepository
from src.modules.fulfillment.ports.outbound.repositories.person_planning_repository import (
    IPersonPlanningRepository,
)

FULL_TENDING = 100.0


@dataclass(frozen=True)
class CrewLoadSources:
    """What the crew load reads besides the walk, loaded before it."""

    crews: list[Crew]
    plannings: dict[int, PersonPlanning]
    # The default shifts and the shifts the exceptions name.
    shifts: dict[int, Shift]
    absences: list[PersonAbsence]
    machines: dict[int, MachinePlanning]
    shift_exceptions: list[PersonShiftException] = field(default_factory=list)


@dataclass(frozen=True)
class WalkView:
    """The parts of the board's walk the crew load reads."""

    scheduled: list[ScheduledOrder]
    orders_by_id: dict[int, ProductionOrder]
    lots_by_id: dict[int, ProductionLot | None]
    machine_calendars: dict[int, MachineCalendar]
    manual_calendar: MachineCalendar


class CrewLoadReader:
    def __init__(
        self,
        crews: ICrewRepository,
        shifts: IShiftRepository,
        planning: IPersonPlanningRepository,
    ) -> None:
        self._crews = crews
        self._shifts = shifts
        self._planning = planning

    async def load(
        self, machine_ids: list[int], date_from: date, date_to: date, today: date
    ) -> CrewLoadSources | None:
        """None while no crew exists, so the board shows no crew load."""
        crews = await self._crews.get_all()
        if not crews:
            return None
        user_ids = sorted({m.user_id for crew in crews for m in crew.members})
        plannings = {p.user_id: p for p in await self._planning.get_people_by_user_ids(user_ids)}
        first = min(date_from, today)
        last = max(date_to, today + timedelta(days=FOUR_WEEKS - 1))
        exceptions = await self._planning.get_shift_exceptions(user_ids, first, last)
        shift_ids = sorted(
            {p.default_shift_id for p in plannings.values() if p.default_shift_id}
            | {e.shift_id for e in exceptions if e.shift_id}
        )
        return CrewLoadSources(
            crews=crews,
            plannings=plannings,
            shifts={s.id: s for s in await self._shifts.get_by_ids(shift_ids)},
            absences=await self._planning.get_absences(user_ids, first, last),
            machines=await self.load_machines(machine_ids),
            shift_exceptions=exceptions,
        )

    async def load_machines(self, machine_ids: list[int]) -> dict[int, MachinePlanning]:
        """The machines' planning rows, also while no crew exists."""
        return {
            m.machine_id: m for m in await self._planning.get_machines_by_machine_ids(machine_ids)
        }


def compute_board_crew_load(
    sources: CrewLoadSources,
    walk: WalkView,
    now: datetime,
    date_from: date,
    date_to: date,
) -> CrewLoadResult:
    zone = walk.manual_calendar.zone
    people = people_capacities(sources, walk.manual_calendar)
    calendars = shift_calendars(sources, walk.manual_calendar)
    load = compute_crew_load(
        CrewLoadInput(
            crews=[crew_definition(c) for c in sources.crews],
            people=people,
            absences={(a.user_id, a.absence_date): a.minutes for a in sources.absences},
            orders=[
                demand
                for scheduled in walk.scheduled
                if (demand := _order_demand(scheduled, walk, sources, now)) is not None
            ],
            zone=zone,
            zone_today=now.astimezone(zone).date(),
            range_first=date_from,
            range_last=date_to,
            # The demand is split by the shifts people work, their default
            # shifts and on an exception's day the shift it names; a
            # person's minutes count in the row of the shift worked that day.
            shift_calendars=calendars,
            shift_days={
                (e.user_id, e.exception_date): e.shift_id
                for e in sources.shift_exceptions
                if e.shift_id is not None and e.shift_id in calendars
            },
        )
    )
    return _result(load, sources)


def shift_calendars(sources: CrewLoadSources, plant: MachineCalendar) -> dict[int, MachineCalendar]:
    """Each loaded shift's plain calendar, in the plant's zone with the
    plant's holidays and without anybody's exceptions."""
    return {
        shift.id: build_machine_calendar(
            shift.weekly_hours, None, {}, zone=plant.zone, holidays=plant.holidays
        )
        for shift in sources.shifts.values()
    }


def people_capacities(sources: CrewLoadSources, plant: MachineCalendar) -> list[PersonCapacity]:
    """The capacity of every active crew member, by user id."""
    user_ids = sorted({m.user_id for crew in sources.crews for m in crew.members if m.is_active})
    calendars = person_shift_calendars(
        user_ids,
        sources.plannings,
        shift_calendars(sources, plant),
        sources.shift_exceptions,
        zone=plant.zone,
        holidays=plant.holidays,
    )
    return [
        _person(user_id, sources.plannings.get(user_id), calendars[user_id]) for user_id in user_ids
    ]


def _person(
    user_id: int, planning: PersonPlanning | None, calendar: MachineCalendar | None
) -> PersonCapacity:
    planning = planning or PersonPlanning.default_for(user_id)
    return PersonCapacity(
        user_id=user_id,
        shift_id=planning.default_shift_id,
        shift_calendar=calendar,
        max_daily_minutes=planning.max_daily_minutes,
        plannable_share=planning.plannable_share,
    )


def person_shift_calendars(
    user_ids: Iterable[int],
    plannings: Mapping[int, PersonPlanning],
    calendars: Mapping[int, MachineCalendar],
    exceptions: Iterable[PersonShiftException],
    *,
    zone: tzinfo,
    holidays: frozenset[date],
) -> dict[int, MachineCalendar | None]:
    """Each person's working calendar by user id: their default shift's
    calendar from `calendars` with their shift exceptions on top. Without a
    default shift the exception days stand alone on a calendar without
    weekly hours, and without either the person has no calendar."""
    by_user: dict[int, list[PersonShiftException]] = {}
    for exception in exceptions:
        by_user.setdefault(exception.user_id, []).append(exception)
    result: dict[int, MachineCalendar | None] = {}
    for user_id in user_ids:
        planning = plannings.get(user_id)
        shift_id = planning.default_shift_id if planning is not None else None
        default = calendars.get(shift_id) if shift_id is not None else None
        own = by_user.get(user_id)
        if not own:
            result[user_id] = default
            continue
        base = default or MachineCalendar(weekly={}, exceptions={}, zone=zone, holidays=holidays)
        days = {e.exception_date: _exception_day(e, base, calendars, holidays) for e in own}
        result[user_id] = MachineCalendar(
            weekly=base.weekly, exceptions=days, zone=base.zone, holidays=base.holidays
        )
    return result


def _exception_day(
    exception: PersonShiftException,
    base: MachineCalendar,
    calendars: Mapping[int, MachineCalendar],
    holidays: frozenset[date],
) -> tuple[WorkInterval, ...]:
    """The intervals of the exception's day: the named shift's hours on its
    weekday, or else the default shift's, with the extra minutes added to
    the interval that ends last. A named shift opens a plant holiday for the
    person, as a machine's calendar exception opens it for the machine;
    extra minutes alone do not, so a holiday still closes such a day."""
    day = exception.exception_date
    named = calendars.get(exception.shift_id) if exception.shift_id is not None else None
    if named is None and day in holidays:
        return ()
    intervals = list((named or base).weekly.get(day.weekday(), ()))
    if intervals and exception.extra_minutes:
        last = max(
            range(len(intervals)), key=lambda i: intervals[i].start_minute + intervals[i].minutes
        )
        longer = min(intervals[last].minutes + exception.extra_minutes, MINUTES_PER_DAY)
        intervals[last] = WorkInterval(intervals[last].start_minute, longer)
    return day_intervals(intervals)


def crew_definition(crew: Crew) -> CrewDefinition:
    """A deactivated member is named too. They have no minutes to draw, so work
    only they could do waits for people instead of running without any."""
    return CrewDefinition(
        crew_id=crew.id,
        member_ids=frozenset(crew.member_ids),
        fabrication_method_ids=frozenset(crew.fabrication_method_ids),
        inspection_method_ids=frozenset(crew.inspection_method_ids),
    )


def _order_demand(
    scheduled: ScheduledOrder, walk: WalkView, sources: CrewLoadSources, now: datetime
) -> OrderDemand | None:
    order = walk.orders_by_id.get(scheduled.order_id)
    if order is None or scheduled.planned_start is None or scheduled.planned_end is None:
        return None
    machine_id = order.machine_id or scheduled.trial_machine_id
    calendar = (
        walk.machine_calendars.get(machine_id) if machine_id is not None else None
    ) or walk.manual_calendar
    start = max(scheduled.planned_start, now)
    end = scheduled.planned_end
    if end <= start:
        return None
    windows = _windows_between(calendar, start, end)
    machine = sources.machines.get(machine_id) if machine_id is not None else None
    steps = tuple(_step_demand(s, order.quantity, machine, machine_id) for s in _steps(order, walk))
    return OrderDemand(order_id=order.id, windows=windows, steps=steps)


def _windows_between(
    calendar: MachineCalendar, start: datetime, end: datetime
) -> tuple[tuple[datetime, datetime], ...]:
    first = start.astimezone(calendar.zone).date() - timedelta(days=1)
    last = end.astimezone(calendar.zone).date()
    windows = []
    for offset in range((last - first).days + 1):
        for w_start, w_end in calendar.windows_on(first + timedelta(days=offset)):
            clipped = (max(w_start, start), min(w_end, end))
            if clipped[0] < clipped[1]:
                windows.append(clipped)
    return tuple(windows)


def _steps(order: ProductionOrder, walk: WalkView) -> list[LotStep]:
    return order_steps(order, walk.lots_by_id)


def order_steps(
    order: ProductionOrder, lots_by_id: Mapping[int, ProductionLot | None]
) -> list[LotStep]:
    """The steps of the order's lot position, none while its lot is unknown."""
    lot = lots_by_id.get(order.lot_id)
    if lot is None:
        return []
    for position in lot.positions:
        if position.id == order.lot_position_id:
            return position.steps
    return []


def _step_demand(
    step: LotStep, quantity: float, machine: MachinePlanning | None, machine_id: int | None
) -> StepDemand:
    on_machine = machine_id is not None
    if step.unattended_share is not None:
        unattended = step.unattended_share if on_machine else 0.0
    else:
        unattended = (machine.default_unattended_share if machine else 0.0) if on_machine else 0.0
    tending = (machine.tending_load if machine else FULL_TENDING) if on_machine else FULL_TENDING
    per_piece, _source = resolve_effective_per_piece_minutes(step)
    return StepDemand(
        fabrication_method_id=step.fabrication_method_id,
        inspection_method_id=step.inspection_method_id,
        setup_minutes=float(step.estimated_setup_minutes or 0),
        processing_minutes=quantity * per_piece,
        unattended_share=unattended,
        tending_load=tending,
        persons_required=step.method_persons_required,
    )


def _week(week: date, cell: LoadCell | None) -> CrewLoadWeekResult:
    cell = cell or LoadCell()
    return CrewLoadWeekResult(
        week_start=week,
        demand_minutes=round(cell.demand),
        available_minutes=round(cell.available),
    )


def _result(load: CrewLoad, sources: CrewLoadSources) -> CrewLoadResult:
    names = {m.user_id: m.full_name for crew in sources.crews for m in crew.members}
    crews = []
    for crew in sources.crews:
        rows = load.crews[crew.id]
        shift_ids = sorted(
            rows.by_shift,
            key=lambda s: (s is None, sources.shifts[s].sort_order if s else 0, s or 0),
        )
        crews.append(
            CrewLoadCrewResult(
                crew_id=crew.id,
                crew_name=crew.name,
                rows=[
                    CrewLoadShiftRowResult(
                        shift_id=shift_id,
                        shift_name=sources.shifts[shift_id].name if shift_id else None,
                        weeks=[_week(w, rows.by_shift[shift_id].get(w)) for w in load.weeks],
                    )
                    for shift_id in shift_ids
                ],
                four_weeks_demand_minutes=round(rows.four_weeks.demand),
                four_weeks_available_minutes=round(rows.four_weeks.available),
            )
        )
    return CrewLoadResult(
        weeks=load.weeks,
        crews=crews,
        shop=[_week(w, load.shop.get(w)) for w in load.weeks],
        shop_four_weeks_demand_minutes=round(load.shop_four_weeks.demand),
        shop_four_weeks_available_minutes=round(load.shop_four_weeks.available),
        uncovered=[
            CrewLoadWeekResult(
                week_start=w, demand_minutes=round(load.uncovered.get(w, 0.0)), available_minutes=0
            )
            for w in load.weeks
        ],
        people_without_shift=sorted(
            (names.get(user_id, "") for user_id in load.people_without_shift), key=str.casefold
        ),
    )
