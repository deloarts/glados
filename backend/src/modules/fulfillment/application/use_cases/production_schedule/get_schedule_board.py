"""Read-only schedule board. The constructive engine dates it on every read
as it dates the recompute, without persisting and within a time budget
shorter than the recompute's, so the board stays correct even if a
recompute was missed. It includes the unassigned bucket planners work from.

When the engine fails, the board shows the dates the last successful
recompute stored and the response says so. A pool order then stays on its
pool without a trial member, and no order carries a start reason."""

from dataclasses import dataclass
from datetime import date
from datetime import datetime
from datetime import timedelta
from datetime import tzinfo

from anyio import to_thread

from src.modules.fulfillment.application.dto.production_schedule_dto import MachineCapacityDayResult
from src.modules.fulfillment.application.dto.production_schedule_dto import (
    ScheduleBoardMachineResult,
)
from src.modules.fulfillment.application.dto.production_schedule_dto import ScheduleBoardOrderResult
from src.modules.fulfillment.application.dto.production_schedule_dto import ScheduleBoardPoolResult
from src.modules.fulfillment.application.dto.production_schedule_dto import ScheduleBoardResult
from src.modules.fulfillment.application.services.crew_load_service import CrewLoadReader
from src.modules.fulfillment.application.services.crew_load_service import CrewLoadSources
from src.modules.fulfillment.application.services.crew_load_service import WalkView
from src.modules.fulfillment.application.services.crew_load_service import compute_board_crew_load
from src.modules.fulfillment.application.services.scheduling_context import SchedulingRepos
from src.modules.fulfillment.application.use_cases.production_schedule._walk_inputs import (
    ScheduleWalkInputs,
)
from src.modules.fulfillment.application.use_cases.production_schedule._walk_inputs import (
    build_schedule_walk_inputs,
)
from src.modules.fulfillment.application.use_cases.production_schedule.engine_dating import (
    EngineFailure,
)
from src.modules.fulfillment.application.use_cases.production_schedule.engine_dating import (
    date_with_engine,
)
from src.modules.fulfillment.application.use_cases.production_schedule.engine_dating import (
    dating_snapshot,
)
from src.modules.fulfillment.domain.entities.admin_settings.planning import AdminPlanningSettings
from src.modules.fulfillment.domain.entities.admin_settings.production import (
    AdminProductionSettings,
)
from src.modules.fulfillment.domain.entities.machine_pool import MachinePool
from src.modules.fulfillment.domain.entities.production_machine import ProductionMachine
from src.modules.fulfillment.domain.entities.production_order import ProductionOrder
from src.modules.fulfillment.domain.services.commitment_rules import is_committed_day_late
from src.modules.fulfillment.domain.services.scheduling import OrderSchedulingContext
from src.modules.fulfillment.domain.services.scheduling import ScheduledOrder
from src.modules.fulfillment.domain.services.scheduling import ScheduleWalkResult
from src.modules.fulfillment.domain.services.scheduling import compute_daily_capacity
from src.modules.fulfillment.domain.services.scheduling import compute_order_conflicts
from src.modules.fulfillment.ports.outbound.fulfillment_settings_repository import (
    IFulfillmentSettingsRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.machine_calendar_repository import (
    IMachineCalendarRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.machine_downtime_repository import (
    IMachineDowntimeRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.machine_pool_repository import (
    IMachinePoolRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_machine_repository import (
    IProductionMachineRepository,
)
from src.modules.fulfillment.ports.outbound.schedule_recompute_generation_port import (
    IScheduleRecomputeGenerationCounter,
)
from src.modules.platform.application.services.tenant_timezone import tenant_zone
from src.modules.platform.infrastructure.logging.logger import log
from src.modules.platform.ports.outbound.unit_of_work_port import IUnitOfWork
from src.shared_kernel.domain.services.clock import now_utc

# The longest the engine may take on the board's read path; a longer budget
# in the planning settings applies to the recompute only. A read waits on it,
# so it stays short.
BOARD_ENGINE_BUDGET_SECONDS = 3.0


@dataclass(frozen=True)
class BoardDating:
    """One dating of the board: what it read, the dates, and the engine's
    failure when the stored dates stood in for it."""

    now: datetime
    zone: tzinfo
    machines: list[ProductionMachine]
    pools: list[MachinePool]
    inputs: ScheduleWalkInputs
    result: ScheduleWalkResult
    engine_failure: EngineFailure | None


def _scheduled_as_stored(
    contexts: list[OrderSchedulingContext], inputs: ScheduleWalkInputs, now: datetime
) -> list[ScheduledOrder]:
    scheduled = []
    for ctx in contexts:
        order = inputs.orders_by_id[ctx.order_id]
        scheduled.append(
            ScheduledOrder(
                order_id=order.id,
                planned_start=order.planned_start,
                planned_end=order.planned_end,
                conflicts=compute_order_conflicts(ctx, order.planned_end, now),
            )
        )
    return scheduled


def stored_dates(inputs: ScheduleWalkInputs, now: datetime) -> ScheduleWalkResult:
    """The board's dates when the engine fails: every order's window as the
    last successful recompute stored it, with the conflicts its stored state
    shows."""
    return ScheduleWalkResult(
        by_machine={
            machine_id: _scheduled_as_stored(queue, inputs, now)
            for machine_id, queue in inputs.machine_queues.items()
        },
        by_pool={
            pool_id: _scheduled_as_stored(queue, inputs, now)
            for pool_id, queue in inputs.pool_queues.items()
        },
        manual=_scheduled_as_stored(inputs.manual_queue, inputs, now),
        unassigned=_scheduled_as_stored(inputs.unassigned, inputs, now),
        machine_cursors={},
    )


def _to_order_result(
    scheduled: ScheduledOrder, order: ProductionOrder, dating: BoardDating
) -> ScheduleBoardOrderResult:
    """The committed day is judged by the start the board shows, which the
    stored one may lag."""
    return ScheduleBoardOrderResult(
        order_id=order.id,
        production_order_number=order.production_order_number,
        lot_id=order.lot_id,
        lot_number=order.lot_number,
        project_number=order.project_number,
        made_item_id=order.made_item_id,
        made_item_part_number=order.made_item_part_number,
        made_item_revision=order.made_item_revision,
        quantity=order.quantity,
        queue_sequence=order.queue_sequence,
        status=order.status,
        pinned=order.pinned,
        planned_start=scheduled.planned_start,
        planned_end=scheduled.planned_end,
        estimated_duration_minutes=order.estimated_duration_minutes,
        lot_position_sequence=order.lot_position_sequence,
        lot_position_count=order.lot_position_count,
        conflicts=scheduled.conflicts,
        machine_pool_id=order.machine_pool_id,
        is_floating=order.machine_id is None and order.machine_pool_id is not None,
        trial_machine_id=scheduled.trial_machine_id,
        committed_day=order.committed_day,
        delivery_late=order.delivery_late,
        committed_day_late=is_committed_day_late(
            order, scheduled.planned_start, dating.now.astimezone(dating.zone).date(), dating.zone
        ),
        delivery_target_date=order.delivery_target_date,
        delivery_days_late=order.delivery_days_late,
        lot_released=order.lot_released,
        edit_version=order.edit_version,
    )


class GetScheduleBoard:
    def __init__(
        self,
        repos: SchedulingRepos,
        machine_repo: IProductionMachineRepository,
        calendar_repo: IMachineCalendarRepository,
        settings_repo: IFulfillmentSettingsRepository,
        pool_repo: IMachinePoolRepository | None = None,
        downtime_repo: IMachineDowntimeRepository | None = None,
        generation_counter: IScheduleRecomputeGenerationCounter | None = None,
        uow: IUnitOfWork | None = None,
        crew_load: CrewLoadReader | None = None,
    ) -> None:
        self._repos = repos
        self._crew_load = crew_load
        self._uow = uow
        self._generation_counter = generation_counter
        self._machines = machine_repo
        self._calendars = calendar_repo
        self._settings = settings_repo
        self._pools = pool_repo
        self._downtimes = downtime_repo

    async def execute(self, date_from: date, date_to: date) -> ScheduleBoardResult:
        dates = [date_from + timedelta(days=i) for i in range((date_to - date_from).days + 1)]
        settings = await self._settings.get_production()
        planning = await self._settings.get_planning()
        dating, crew_sources = await self._date(settings, planning, date_from, date_to)
        now, pools, active_machines = dating.now, dating.pools, dating.machines
        result, inputs = dating.result, dating.inputs

        machine_results = self._build_machine_results(active_machines, result, dating, dates)
        unassigned_results = self._build_unassigned_results(
            result, dating, {pool.id for pool in pools}
        )
        pool_results = self._build_pool_results(pools, machine_results, result, dating, dates)

        return ScheduleBoardResult(
            machines=machine_results,
            pools=pool_results,
            unassigned=unassigned_results,
            stale_since=await self._stale_since(),
            engine_failed=dating.engine_failure is not None,
            crew_load=(
                compute_board_crew_load(
                    crew_sources,
                    WalkView(
                        scheduled=result.all_orders(),
                        orders_by_id=inputs.orders_by_id,
                        lots_by_id=inputs.prefetch.lots_by_id,
                        machine_calendars=inputs.machine_calendars,
                        manual_calendar=inputs.manual_calendar,
                    ),
                    now,
                    date_from,
                    date_to,
                )
                if crew_sources is not None
                else None
            ),
        )

    async def _date(
        self,
        settings: AdminProductionSettings,
        planning: AdminPlanningSettings,
        date_from: date,
        date_to: date,
    ) -> tuple[BoardDating, CrewLoadSources | None]:
        """Dates the board with the engine, or with the stored dates when it
        fails. The crew load's people are read with the board's other reads,
        before the dating ends their transaction."""
        now = now_utc()
        zone = await tenant_zone(self._settings)
        today = now.astimezone(zone).date()
        machines = await self._load_active_machines()
        crew_sources = (
            await self._crew_load.load([m.id for m in machines], date_from, date_to, today)
            if self._crew_load is not None
            else None
        )
        pools = await self._load_active_pools()
        inputs = await self._build_inputs(settings, now, zone, pools, [m.id for m in machines])
        snapshot = await dating_snapshot(
            inputs,
            now,
            crew_load=self._crew_load,
            plan_with_people=planning.plan_with_people,
            today=today,
        )
        # The reads are done; ending their transaction keeps the CPU phase
        # from sitting idle in one, which the server ends after a while. The
        # board writes nothing, so it ends the way the request would.
        if self._uow is not None:
            await self._uow.rollback()
        engine_run = await to_thread.run_sync(
            date_with_engine,
            snapshot,
            min(float(planning.engine_time_budget_seconds), BOARD_ENGINE_BUDGET_SECONDS),
        )
        if engine_run.result is not None:
            return BoardDating(
                now, zone, machines, pools, inputs, engine_run.result, None
            ), crew_sources
        failure = engine_run.failure
        log.warning(
            f"The engine could not date the schedule board "
            f"({failure.kind if failure else 'error'}); it shows the stored dates instead."
        )
        dating = BoardDating(now, zone, machines, pools, inputs, stored_dates(inputs, now), failure)
        return dating, crew_sources

    async def _stale_since(self) -> datetime | None:
        """Since when the stored dates await a walk; None when the
        coordinator is not wired or not reachable."""
        if self._generation_counter is None:
            return None
        try:
            return await self._generation_counter.stale_since()
        except Exception:
            log.warning("Could not read whether the schedule awaits a walk.", exc_info=True)
            return None

    async def _load_active_pools(self) -> list[MachinePool]:
        """Every active pool; get_multi would clamp to one page."""
        if self._pools is None:
            return []
        pools = await self._pools.get_all()
        return [p for p in pools if not p.archived]

    async def _load_active_machines(self) -> list[ProductionMachine]:
        """Every active machine; get_multi would clamp to one page."""
        machines = await self._machines.get_all()
        return [m for m in machines if not m.archived]

    async def _build_inputs(
        self,
        settings: AdminProductionSettings,
        now: datetime,
        zone: tzinfo,
        pools: list[MachinePool],
        active_machine_ids: list[int],
    ) -> ScheduleWalkInputs:
        """The inputs of one unified walk, as in the recompute."""
        orders = await self._repos.orders.get_all_non_terminal()
        return await build_schedule_walk_inputs(
            orders,
            self._repos,
            self._machines,
            self._calendars,
            self._pools,
            settings,
            settings.response_time_days,
            pools=pools,
            # Idle machines still get a capacity row.
            extra_machine_ids=active_machine_ids,
            downtime_repo=self._downtimes,
            now=now,
            zone=zone,
        )

    def _build_machine_results(
        self,
        active_machines: list[ProductionMachine],
        result: ScheduleWalkResult,
        dating: BoardDating,
        dates: list[date],
    ) -> list[ScheduleBoardMachineResult]:
        """Per-machine capacity and orders. Capacity counts floating pool
        orders placed on the machine, but `orders` lists only
        machine-assigned ones, since the pool's machine choice is deferred."""
        inputs = dating.inputs
        orders_by_id = inputs.orders_by_id
        machine_results = []
        for machine in active_machines:
            machine_scheduled = result.by_machine.get(machine.id, [])
            floating_on_machine = [
                s
                for pool_scheduled in result.by_pool.values()
                for s in pool_scheduled
                if s.trial_machine_id == machine.id
            ]
            calendar = inputs.machine_calendars[machine.id]
            capacity = compute_daily_capacity(
                calendar, machine_scheduled + floating_on_machine, dates
            )
            machine_results.append(
                ScheduleBoardMachineResult(
                    machine_id=machine.id,
                    machine_internal_name=machine.internal_name,
                    orders=[
                        _to_order_result(s, orders_by_id[s.order_id], dating)
                        for s in machine_scheduled
                        if s.order_id in orders_by_id
                    ],
                    capacity=[
                        MachineCapacityDayResult(
                            date=d,
                            booked_minutes=booked,
                            available_minutes=available,
                            overbooked_minutes=max(0, booked - available),
                        )
                        for d, (booked, available) in capacity.items()
                    ],
                )
            )
        return machine_results

    def _build_unassigned_results(
        self,
        result: ScheduleWalkResult,
        dating: BoardDating,
        shown_pool_ids: set[int],
    ) -> list[ScheduleBoardOrderResult]:
        """The unassigned and manual buckets, plus the floating orders of
        pools the board has no row for, pools without members and archived
        ones, whose orders would otherwise be dropped."""
        inputs = dating.inputs
        orders_by_id = inputs.orders_by_id
        unassigned_results = [
            _to_order_result(s, orders_by_id[s.order_id], dating)
            for s in result.unassigned + result.manual
            if s.order_id in orders_by_id
        ]
        for pool_id, pool_scheduled in result.by_pool.items():
            if pool_id in inputs.pool_members and pool_id in shown_pool_ids:
                continue
            unassigned_results = unassigned_results + [
                _to_order_result(s, orders_by_id[s.order_id], dating)
                for s in pool_scheduled
                if s.order_id in orders_by_id
            ]
        return unassigned_results

    def _build_pool_results(
        self,
        pools: list[MachinePool],
        machine_results: list[ScheduleBoardMachineResult],
        result: ScheduleWalkResult,
        dating: BoardDating,
        dates: list[date],
    ) -> list[ScheduleBoardPoolResult]:
        """A pool's capacity is the per-date sum of its members' capacity."""
        if self._pools is None:
            return []
        inputs = dating.inputs
        orders_by_id = inputs.orders_by_id
        capacity_by_machine_id = {m.machine_id: m.capacity for m in machine_results}
        orders_by_machine_id = {m.machine_id: m.orders for m in machine_results}
        pool_results: list[ScheduleBoardPoolResult] = []
        for pool in pools:
            capacity_by_date: dict[date, list[int]] = {d: [0, 0] for d in dates}
            for member_id in pool.active_machine_ids:
                for day in capacity_by_machine_id.get(member_id, []):
                    totals = capacity_by_date.setdefault(day.date, [0, 0])
                    totals[0] += day.booked_minutes
                    totals[1] += day.available_minutes
            pool_capacity = [
                MachineCapacityDayResult(
                    date=d,
                    booked_minutes=b,
                    available_minutes=a,
                    overbooked_minutes=max(0, b - a),
                )
                for d, (b, a) in sorted(capacity_by_date.items())
            ]
            pool_orders = [
                order_result
                for member_id in pool.active_machine_ids
                for order_result in orders_by_machine_id.get(member_id, [])
                if order_result.machine_pool_id == pool.id
            ] + [
                _to_order_result(s, orders_by_id[s.order_id], dating)
                for s in result.by_pool.get(pool.id, [])
                if s.order_id in orders_by_id
            ]
            pool_results.append(
                ScheduleBoardPoolResult(
                    pool_id=pool.id,
                    pool_name=pool.name,
                    machine_ids=pool.active_machine_ids,
                    orders=pool_orders,
                    capacity=pool_capacity,
                )
            )
        return pool_results
