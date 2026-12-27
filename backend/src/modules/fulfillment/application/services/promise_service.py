"""Keeps the lot and project promises current after every schedule walk.

RecomputeMachineSchedule calls it at each exit of a walk that ran, inside
the recompute lock, in a transaction of its own on the walk's session after
the walk's final commit. So walks and promises stay in one serial order. It
reads what it needs again in that transaction, through the same chain
description the walk uses, and takes from the walk's in-memory result what
is not persisted: each order's placement reason and the orders caught in a
cycle. A walk without orders passes an empty result, so lots without any
order still get their promise.

Every lot that is neither a draft nor terminal carries a promise. A lot that
completed keeps its row, frozen; a lot that is a draft again, canceled,
scrapped or deleted loses it. A project's promise is the latest forecast
over its open lots and is frozen while it has none.

Only rows whose status, reason, dates or hysteresis state changed are
written, so a walk that moves nothing writes nothing and the lots list is
not refreshed for nothing. Rows are stamped with the walk's time, and a
result older than a stored row is dropped as a whole. A colour change that
held for the hysteresis time and goes between green, yellow and red stages
an event through the outbox before the commit.

The service takes a scheduler-neutral outcome, the planned end and reason
per order, so another scheduler can feed it the same way.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from dataclasses import replace
from datetime import date
from datetime import datetime
from datetime import timedelta
from datetime import tzinfo
from typing import Protocol

from src.modules.fulfillment.application.services.promise_material import resolve_material_readiness
from src.modules.fulfillment.application.services.scheduling_context import SchedulingPrefetch
from src.modules.fulfillment.application.services.scheduling_context import SchedulingRepos
from src.modules.fulfillment.application.services.scheduling_context import build_machine_calendars
from src.modules.fulfillment.application.services.scheduling_context import describe_lot_chain
from src.modules.fulfillment.application.services.scheduling_context import holiday_dates
from src.modules.fulfillment.application.services.scheduling_context import prefetch_scheduling_data
from src.modules.fulfillment.domain.entities.production_lot import ProductionLot
from src.modules.fulfillment.domain.entities.production_order import ProductionOrder
from src.modules.fulfillment.domain.entities.promise_status import LotPromiseStatus
from src.modules.fulfillment.domain.entities.promise_status import ProjectPromiseStatus
from src.modules.fulfillment.domain.events.promise_events import LotPromiseChanged
from src.modules.fulfillment.domain.events.promise_events import ProjectPromiseChanged
from src.modules.fulfillment.domain.services.promise import ForecastEnvironment
from src.modules.fulfillment.domain.services.promise import HeldStatus
from src.modules.fulfillment.domain.services.promise import LotForecast
from src.modules.fulfillment.domain.services.promise import LotForecastInput
from src.modules.fulfillment.domain.services.promise import LotPromiseSnapshot
from src.modules.fulfillment.domain.services.promise import MaterialReadiness
from src.modules.fulfillment.domain.services.promise import ScheduledEnd
from src.modules.fulfillment.domain.services.promise import apply_hysteresis
from src.modules.fulfillment.domain.services.promise import forecast_lot
from src.modules.fulfillment.domain.services.promise import forecast_project
from src.modules.fulfillment.domain.services.promise import promise_status
from src.modules.fulfillment.domain.services.scheduling import MachineCalendar
from src.modules.fulfillment.domain.services.scheduling import ScheduleWalkResult
from src.modules.fulfillment.domain.services.scheduling import build_machine_calendar
from src.modules.fulfillment.domain.value_objects.production_status import (
    ACTIVE_PRODUCTION_ORDER_STATUSES,
)
from src.modules.fulfillment.domain.value_objects.promise_status import SIGNAL_PROMISE_STATUSES
from src.modules.fulfillment.domain.value_objects.promise_status import PromiseReason
from src.modules.fulfillment.domain.value_objects.promise_status import PromiseStatus
from src.modules.fulfillment.ports.outbound.repositories.machine_calendar_repository import (
    IMachineCalendarRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.machine_downtime_repository import (
    IMachineDowntimeRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.promise_status_repository import (
    IPromiseStatusRepository,
)
from src.modules.platform.application.services.tenant_timezone import tenant_zone
from src.modules.platform.infrastructure.logging.logger import log
from src.modules.platform.ports.outbound.event_bus_port import IEventBus
from src.modules.platform.ports.outbound.unit_of_work_port import IUnitOfWork
from src.modules.workspace.domain.entities.project import Project
from src.modules.workspace.ports.outbound.workspace_queries import IProjectQueries
from src.modules.workspace.ports.outbound.workspace_queries import ProjectFilterDto
from src.shared_kernel.domain.services.clock import as_utc

_SCHEDULER_REASONS = {
    "ready_now": PromiseReason.READY_NOW,
    "queue": PromiseReason.QUEUE,
    "predecessor": PromiseReason.PREDECESSOR,
    "order_line": PromiseReason.ORDER_LINE,
    "raw_material": PromiseReason.RAW_MATERIAL,
    "not_before": PromiseReason.NOT_BEFORE,
    "in_progress": PromiseReason.IN_PROGRESS,
    "pinned": PromiseReason.PINNED,
}


@dataclass(frozen=True)
class WalkOutcome:
    """What one scheduler run gave the promise: when it ran, each order's
    planned end with its reason, and the orders it found waiting on each
    other in a cycle."""

    walk_at: datetime
    scheduled: Mapping[int, ScheduledEnd]
    cycle_order_ids: frozenset[int] = frozenset()


class IWalkObserver(Protocol):
    async def after_walk(self, outcome: WalkOutcome) -> None: ...


def walk_outcome(
    result: ScheduleWalkResult, walk_at: datetime, cycle_order_ids: frozenset[int] = frozenset()
) -> WalkOutcome:
    """The outcome of a dating run: its placements with the reason mapped
    to the promise's own list."""
    scheduled: dict[int, ScheduledEnd] = {}
    for order in result.all_orders():
        kind = order.reason.kind if order.reason is not None else "ready_now"
        scheduled[order.order_id] = ScheduledEnd(
            planned_end=order.planned_end,
            reason=_SCHEDULER_REASONS.get(kind, PromiseReason.READY_NOW),
        )
    return WalkOutcome(
        walk_at=walk_at,
        scheduled=scheduled,
        cycle_order_ids=cycle_order_ids,
    )


@dataclass(frozen=True)
class PromiseChange:
    """How a lot's or a project's promise would change: its stored status
    and forecast finish against the ones a scheduler run would give. The
    status after is the computed one, before the hysteresis holds it. A
    lot's change names its project, a project's own change does not."""

    id: int
    number: str
    target_date: date | None
    before_status: PromiseStatus | None
    after_status: PromiseStatus
    before_finish: datetime | None
    after_finish: datetime | None
    project_number: str | None = None

    @property
    def turns(self) -> bool:
        return self.before_status is not None and self.before_status != self.after_status


@dataclass(frozen=True)
class PromisePreview:
    """The lots and projects whose promise a scheduler run would change."""

    lots: list[PromiseChange]
    projects: list[PromiseChange]


class IPromisePreview(Protocol):
    async def preview(self, outcome: WalkOutcome) -> PromisePreview: ...


def _promise_change(
    id: int,
    number: str,
    target: date | None,
    stored: LotPromiseStatus | ProjectPromiseStatus | None,
    status: PromiseStatus,
    finish: datetime | None,
    zone: tzinfo,
    project_number: str | None = None,
) -> PromiseChange | None:
    """The change of one promise, None while its status and the tenant day
    of its forecast finish stay, since a finish that moves by minutes reads
    the same."""
    before_status = stored.status if stored is not None else None
    before = stored.forecast_finish if stored is not None else None
    before_finish = as_utc(before) if before is not None else None
    finish = as_utc(finish) if finish is not None else None

    def day(moment: datetime | None) -> date | None:
        return moment.astimezone(zone).date() if moment is not None else None

    if before_status == status and day(before_finish) == day(finish):
        return None
    return PromiseChange(
        id=id,
        number=number,
        target_date=target,
        before_status=before_status,
        after_status=status,
        before_finish=before_finish,
        after_finish=finish,
        project_number=project_number,
    )


def _held(row: LotPromiseStatus | ProjectPromiseStatus | None) -> HeldStatus | None:
    if row is None:
        return None
    return HeldStatus(row.status, row.status_since, row.pending_status, row.pending_since)


def _state(row: LotPromiseStatus | ProjectPromiseStatus) -> tuple[object, ...]:
    """What a row says, apart from when it was computed."""
    common = (
        row.status,
        row.reason,
        row.estimated,
        row.assumed,
        row.forecast_finish and as_utc(row.forecast_finish),
        row.target_date,
        as_utc(row.status_since),
        row.pending_status,
        row.pending_since and as_utc(row.pending_since),
        row.frozen_at and as_utc(row.frozen_at),
    )
    if isinstance(row, LotPromiseStatus):
        return (*common, row.deciding_position_id)
    return (*common, row.deciding_lot_id, row.lot_count, row.green_lot_count)


def _same_state(
    a: LotPromiseStatus | ProjectPromiseStatus, b: LotPromiseStatus | ProjectPromiseStatus
) -> bool:
    return _state(a) == _state(b)


def _changed(
    stored: LotPromiseStatus | ProjectPromiseStatus | None,
    row: LotPromiseStatus | ProjectPromiseStatus,
) -> bool:
    return stored is None or not _same_state(stored, row)


@dataclass
class _Context:
    now: datetime
    hold: timedelta
    margin: int
    calendar: MachineCalendar
    zone: tzinfo


@dataclass
class _Loaded:
    """What one refresh read."""

    open_ids: set[int]
    lots: list[ProductionLot]
    orders_by_position: dict[int, list[ProductionOrder]]
    prefetch: SchedulingPrefetch
    material: dict[int, MaterialReadiness]
    env: ForecastEnvironment
    projects: dict[int, Project]
    ctx: _Context
    today: date
    default_external_lead_days: int


class RefreshPromises:
    def __init__(
        self,
        promises: IPromiseStatusRepository,
        repos: SchedulingRepos,
        calendar_repo: IMachineCalendarRepository,
        projects: IProjectQueries,
        downtime_repo: IMachineDowntimeRepository | None = None,
        *,
        uow: IUnitOfWork,
        event_bus: IEventBus,
    ) -> None:
        self._promises = promises
        self._repos = repos
        self._calendars = calendar_repo
        self._projects = projects
        self._downtimes = downtime_repo
        self._uow = uow
        self._bus = event_bus

    async def after_walk(self, outcome: WalkOutcome) -> None:
        await self.execute(outcome)

    async def execute(self, outcome: WalkOutcome) -> None:
        now = as_utc(outcome.walk_at)
        stored_lots = {s.lot_id: s for s in await self._promises.get_all_lot_statuses()}
        stored_projects = {s.project_id: s for s in await self._promises.get_all_project_statuses()}
        walked = [as_utc(s.walk_at) for s in stored_lots.values()]
        walked += [as_utc(s.walk_at) for s in stored_projects.values()]
        if walked and max(walked) > now:
            log.info("Lot promises skipped: a newer walk already wrote them.")
            return
        loaded = await self._load(outcome, now, set(stored_projects))
        lot_rows, snapshots = await self._lot_rows(loaded, outcome, stored_lots)
        lot_numbers = {lot.id: lot.lot_number for lot in loaded.lots}
        project_rows = [
            await self._next_project_row(
                project_id,
                snapshots.get(project_id, []),
                loaded.projects.get(project_id),
                stored_projects.get(project_id),
                lot_numbers,
                loaded.ctx,
            )
            for project_id in sorted(set(snapshots) | set(stored_projects))
        ]
        changed_lots = [r for r in lot_rows if _changed(stored_lots.get(r.lot_id), r)]
        changed_projects = [
            r
            for r in project_rows
            if r is not None and _changed(stored_projects.get(r.project_id), r)
        ]
        await self._promises.save_lot_statuses(changed_lots)
        await self._retire_lots(stored_lots, loaded.open_ids, now)
        await self._promises.save_project_statuses(changed_projects)
        await self._promises.delete_project_statuses(
            [pid for pid in stored_projects if pid not in loaded.projects]
        )
        await self._uow.commit()
        log.info(
            f"Lot promises: {len(lot_rows)} lot(s), {len(changed_lots)} changed; "
            f"{len(project_rows)} project(s), {len(changed_projects)} changed."
        )

    async def preview(self, outcome: WalkOutcome) -> PromisePreview:
        """What the promises would say after `outcome`, against what they
        say now, without saving anything or signalling a change. It reads as
        execute does, so a draft can show the promises it would turn."""
        now = as_utc(outcome.walk_at)
        stored_lots = {s.lot_id: s for s in await self._promises.get_all_lot_statuses()}
        stored_projects = {s.project_id: s for s in await self._promises.get_all_project_statuses()}
        loaded = await self._load(outcome, now, set(stored_projects))
        ctx = loaded.ctx
        prefetch = loaded.prefetch
        lots: list[PromiseChange] = []
        snapshots: dict[int, list[LotPromiseSnapshot]] = {}
        for lot in loaded.lots:
            forecast = await self._forecast(lot, loaded, outcome)
            project = loaded.projects.get(lot.project_id)
            target = prefetch.target_date_by_lot.get(lot.id) or (
                project.required_delivery_date_made if project is not None else None
            )
            status = promise_status(forecast.finish, target, ctx.margin, ctx.calendar, ctx.zone)
            snapshots.setdefault(lot.project_id, []).append(
                LotPromiseSnapshot(lot_id=lot.id, forecast=forecast, held=status)
            )
            change = _promise_change(
                lot.id,
                lot.lot_number,
                target,
                stored_lots.get(lot.id),
                status,
                forecast.finish,
                ctx.zone,
                project.project_number if project is not None else None,
            )
            if change is not None:
                lots.append(change)
        projects: list[PromiseChange] = []
        for project_id in sorted(snapshots):
            found = loaded.projects.get(project_id)
            if found is None:
                continue
            project_forecast = forecast_project(snapshots[project_id])
            target = found.required_delivery_date_made
            status = promise_status(
                project_forecast.finish, target, ctx.margin, ctx.calendar, ctx.zone
            )
            change = _promise_change(
                project_id,
                found.project_number,
                target,
                stored_projects.get(project_id),
                status,
                project_forecast.finish,
                ctx.zone,
            )
            if change is not None:
                projects.append(change)
        await self._uow.commit()
        return PromisePreview(lots=lots, projects=projects)

    async def _forecast(
        self, lot: ProductionLot, loaded: _Loaded, outcome: WalkOutcome
    ) -> LotForecast:
        prefetch = loaded.prefetch
        chain = await describe_lot_chain(
            lot,
            self._repos,
            prefetch.sibling_orders_by_position,
            prefetch.order_items_by_position,
            loaded.default_external_lead_days,
            prefetch.material_ready_at_by_lot,
            zone=loaded.ctx.zone,
            today=loaded.today,
        )
        return forecast_lot(
            LotForecastInput(
                lot=lot,
                orders_by_position=loaded.orders_by_position,
                chain={p.position_id: p for p in chain},
                material=loaded.material[lot.id],
                cycle_order_ids=outcome.cycle_order_ids,
            ),
            loaded.env,
        )

    async def _load(
        self, outcome: WalkOutcome, now: datetime, stored_project_ids: set[int]
    ) -> _Loaded:
        """Everything the forecasts read, in a fixed number of queries."""
        planning = await self._repos.settings.get_planning()
        production = await self._repos.settings.get_production()
        zone = await tenant_zone(self._repos.settings)
        today = now.astimezone(zone).date()
        holidays = await holiday_dates(self._calendars)
        default_calendar = build_machine_calendar(
            production.default_weekly_hours, None, {}, zone=zone, holidays=holidays
        )
        open_ids = await self._promises.get_open_lot_ids()
        lots = (
            await self._repos.lots.get_by_ids(open_ids, refresh=True, facts_only=True)
            if open_ids
            else []
        )
        position_ids = [p.id for lot in lots for p in lot.positions]
        orders = (
            await self._repos.orders.get_by_lot_position_ids(
                position_ids, refresh=True, facts_only=True
            )
            if position_ids
            else []
        )
        orders_by_position: dict[int, list[ProductionOrder]] = {}
        for order in orders:
            orders_by_position.setdefault(order.lot_position_id, []).append(order)
        machine_ids = sorted(
            {
                o.machine_id
                for o in orders
                if o.machine_id is not None and o.status in ACTIVE_PRODUCTION_ORDER_STATUSES
            }
        )
        machine_calendars = await build_machine_calendars(
            machine_ids,
            self._calendars,
            production.default_weekly_hours,
            self._downtimes,
            now,
            zone=zone,
            holidays=holidays,
        )
        return _Loaded(
            open_ids=set(open_ids),
            lots=lots,
            orders_by_position=orders_by_position,
            prefetch=await prefetch_scheduling_data(
                [], self._repos, lots_by_id={lot.id: lot for lot in lots}, zone=zone, today=today
            ),
            material=await resolve_material_readiness(
                lots, self._repos, planning.default_material_lead_days, zone=zone, today=today
            ),
            env=ForecastEnvironment(
                now=now,
                zone=zone,
                response_time_days=production.response_time_days,
                default_calendar=default_calendar,
                machine_calendars=machine_calendars,
                scheduled=outcome.scheduled,
            ),
            projects=await self._load_projects(
                sorted({lot.project_id for lot in lots} | stored_project_ids)
            ),
            ctx=_Context(
                now=now,
                hold=timedelta(minutes=planning.promise_hysteresis_minutes),
                margin=planning.buffer_margin_working_days,
                calendar=default_calendar,
                zone=zone,
            ),
            today=today,
            default_external_lead_days=production.default_external_lead_days,
        )

    async def _lot_rows(
        self,
        loaded: _Loaded,
        outcome: WalkOutcome,
        stored_lots: Mapping[int, LotPromiseStatus],
    ) -> tuple[list[LotPromiseStatus], dict[int, list[LotPromiseSnapshot]]]:
        """Each open lot's next row, and its snapshot per project."""
        rows: list[LotPromiseStatus] = []
        snapshots: dict[int, list[LotPromiseSnapshot]] = {}
        prefetch = loaded.prefetch
        for lot in loaded.lots:
            forecast = await self._forecast(lot, loaded, outcome)
            project = loaded.projects.get(lot.project_id)
            target = prefetch.target_date_by_lot.get(lot.id) or (
                project.required_delivery_date_made if project is not None else None
            )
            row = await self._next_lot_row(
                lot, forecast, target, stored_lots.get(lot.id), project, loaded.ctx
            )
            rows.append(row)
            snapshots.setdefault(lot.project_id, []).append(
                LotPromiseSnapshot(lot_id=lot.id, forecast=forecast, held=row.status)
            )
        return rows, snapshots

    async def _load_projects(self, project_ids: list[int]) -> dict[int, Project]:
        if not project_ids:
            return {}
        _total, rows = await self._projects.get_multi(
            ProjectFilterDto(ids=project_ids, limit=len(project_ids))
        )
        return {p.id: p for p in rows}

    async def _next_lot_row(
        self,
        lot: ProductionLot,
        forecast: LotForecast,
        target: date | None,
        stored: LotPromiseStatus | None,
        project: Project | None,
        ctx: _Context,
    ) -> LotPromiseStatus:
        computed = promise_status(forecast.finish, target, ctx.margin, ctx.calendar, ctx.zone)
        held, changed_from = apply_hysteresis(_held(stored), computed, ctx.now, ctx.hold)
        if _signals(changed_from, held.status):
            assert changed_from is not None
            await self._bus.publish(
                LotPromiseChanged(
                    lot_id=lot.id,
                    lot_number=lot.lot_number,
                    project_id=lot.project_id,
                    project_number=project.project_number if project else lot.project_number,
                    previous_status=changed_from.value,
                    status=held.status.value,
                    reason=forecast.reason.value,
                    forecast_finish=forecast.finish,
                    target_date=target,
                    estimated=forecast.estimated,
                    assumed=forecast.assumed,
                )
            )
        row = LotPromiseStatus(
            id=stored.id if stored else 0,
            lot_id=lot.id,
            status=held.status,
            reason=forecast.reason,
            deciding_position_id=forecast.deciding_position_id,
            estimated=forecast.estimated,
            assumed=forecast.assumed,
            forecast_finish=forecast.finish,
            target_date=target,
            status_since=held.since,
            pending_status=held.pending,
            pending_since=held.pending_since,
            walk_at=ctx.now,
            computed_at=ctx.now,
            frozen_at=None,
        )
        return replace(row, public_id=stored.public_id) if stored else row

    async def _next_project_row(
        self,
        project_id: int,
        lots: list[LotPromiseSnapshot],
        project: Project | None,
        stored: ProjectPromiseStatus | None,
        lot_numbers: Mapping[int, str],
        ctx: _Context,
    ) -> ProjectPromiseStatus | None:
        if project is None:
            return None
        if not lots:
            if stored is None or stored.frozen_at is not None:
                return stored
            return replace(stored, frozen_at=ctx.now, walk_at=ctx.now, computed_at=ctx.now)
        forecast = forecast_project(lots)
        target = project.required_delivery_date_made
        computed = promise_status(forecast.finish, target, ctx.margin, ctx.calendar, ctx.zone)
        held, changed_from = apply_hysteresis(_held(stored), computed, ctx.now, ctx.hold)
        if _signals(changed_from, held.status):
            assert changed_from is not None
            await self._bus.publish(
                ProjectPromiseChanged(
                    project_id=project_id,
                    project_number=project.project_number,
                    previous_status=changed_from.value,
                    status=held.status.value,
                    reason=forecast.reason.value,
                    forecast_finish=forecast.finish,
                    target_date=target,
                    deciding_lot_number=(
                        lot_numbers.get(forecast.deciding_lot_id)
                        if forecast.deciding_lot_id is not None
                        else None
                    ),
                    estimated=forecast.estimated,
                    assumed=forecast.assumed,
                )
            )
        base = stored or ProjectPromiseStatus(
            id=0,
            project_id=project_id,
            status=held.status,
            reason=forecast.reason,
            deciding_lot_id=None,
            estimated=False,
            assumed=False,
            forecast_finish=None,
            target_date=None,
            lot_count=0,
            green_lot_count=0,
            status_since=held.since,
            pending_status=None,
            pending_since=None,
            walk_at=ctx.now,
            computed_at=ctx.now,
        )
        return replace(
            base,
            status=held.status,
            reason=forecast.reason,
            deciding_lot_id=forecast.deciding_lot_id,
            estimated=forecast.estimated,
            assumed=forecast.assumed,
            forecast_finish=forecast.finish,
            target_date=target,
            lot_count=forecast.lot_count,
            green_lot_count=forecast.green_lot_count,
            status_since=held.since,
            pending_status=held.pending,
            pending_since=held.pending_since,
            walk_at=ctx.now,
            computed_at=ctx.now,
            frozen_at=None,
        )

    async def _retire_lots(
        self, stored: Mapping[int, LotPromiseStatus], open_ids: set[int], now: datetime
    ) -> None:
        """Freezes the row of a lot that completed and deletes the row of
        one that is a draft again, ended otherwise or is gone. Completed
        lots add up for good, so only their ids are read, never the lots."""
        closed_ids = sorted(lot_id for lot_id in stored if lot_id not in open_ids)
        if not closed_ids:
            return
        completed = await self._promises.get_completed_lot_ids()
        freeze: list[LotPromiseStatus] = []
        drop: list[int] = []
        for lot_id in closed_ids:
            row = stored[lot_id]
            if lot_id in completed:
                if row.frozen_at is None:
                    freeze.append(replace(row, frozen_at=now, walk_at=now, computed_at=now))
                continue
            drop.append(lot_id)
        await self._promises.save_lot_statuses(freeze)
        await self._promises.delete_lot_statuses(drop)


def _signals(changed_from: PromiseStatus | None, status: PromiseStatus) -> bool:
    return (
        changed_from is not None
        and changed_from in SIGNAL_PROMISE_STATUSES
        and status in SIGNAL_PROMISE_STATUSES
    )
