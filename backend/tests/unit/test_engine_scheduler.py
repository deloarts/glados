"""
The engine as the only scheduler: the recompute and the board date with it.

The recompute dates every order and stamps who planned it. A failed engine
run writes nothing, keeps the schedule stale with its generation
unprocessed, logs a warning and raises, so the caller can alert. The board
dates with the engine on every read and shows the stored dates, flagged,
when the engine fails.
"""

from dataclasses import replace
from datetime import UTC
from datetime import date
from datetime import datetime
from datetime import timedelta
from typing import Any

import pytest

from src.modules.fulfillment.adapters.inbound.api.schemas.production_schedule_schema import (
    ScheduleBoardResponse,
)
from src.modules.fulfillment.application.dto.production_schedule_dto import ScheduleBoardOrderResult
from src.modules.fulfillment.application.dto.production_schedule_dto import ScheduleBoardResult
from src.modules.fulfillment.application.services.scheduling_context import SchedulingRepos
from src.modules.fulfillment.application.use_cases.production_schedule import get_schedule_board
from src.modules.fulfillment.application.use_cases.production_schedule import (
    recompute_machine_schedule,
)
from src.modules.fulfillment.application.use_cases.production_schedule.engine_dating import (
    EngineDating,
)
from src.modules.fulfillment.application.use_cases.production_schedule.engine_dating import (
    EngineDatingFailedError,
)
from src.modules.fulfillment.application.use_cases.production_schedule.engine_dating import (
    EngineFailure,
)
from src.modules.fulfillment.application.use_cases.production_schedule.get_schedule_board import (
    GetScheduleBoard,
)
from src.modules.fulfillment.application.use_cases.production_schedule.recompute_machine_schedule import (
    RecomputeMachineSchedule,
)
from src.modules.fulfillment.domain.entities.admin_settings.planning import AdminPlanningSettings
from src.modules.fulfillment.domain.entities.admin_settings.production import (
    AdminProductionSettings,
)
from src.modules.fulfillment.domain.entities.production_lot import ProductionLot
from src.modules.fulfillment.domain.entities.production_machine import ProductionMachine
from src.modules.fulfillment.domain.entities.production_order import ProductionOrder
from src.modules.fulfillment.domain.value_objects.schedule_conflict import ScheduleConflictReason
from tests.unit._scheduling_clock import pin_scheduling_clock
from tests.unit._tenant_settings import TenantSettings
from tests.unit.auto_plan._helpers import DEFAULT_WEEKLY_HOURS
from tests.unit.auto_plan._helpers import make_lot
from tests.unit.auto_plan._helpers import make_machine
from tests.unit.auto_plan._helpers import make_order
from tests.unit.auto_plan._helpers import make_pool
from tests.unit.auto_plan.fakes import FakeCalendarRepo
from tests.unit.auto_plan.fakes import FakeEmptyRepo
from tests.unit.auto_plan.fakes import FakeLotRepo
from tests.unit.auto_plan.fakes import FakeMachineRepo
from tests.unit.auto_plan.fakes import FakeOrderRepo
from tests.unit.auto_plan.fakes import FakePoolRepo
from tests.unit.auto_plan.fakes import FakeSettingsRepo
from tests.unit.fakes import FakeUnitOfWork

NOW = datetime(2026, 1, 5, 7, 0, tzinfo=UTC)


def _planning(plan_with_people: bool = True) -> AdminPlanningSettings:
    return AdminPlanningSettings(
        id=1,
        commit_horizon_working_days=5,
        plan_retention_days=400,
        booking_quality_since=datetime(2026, 1, 1, tzinfo=UTC),
        plan_with_people=plan_with_people,
    )


class PlanningSettingsRepo(FakeSettingsRepo):
    """The fake settings with planning settings a test can switch."""

    def __init__(self, planning: AdminPlanningSettings) -> None:
        super().__init__(
            AdminProductionSettings(
                id=1,
                production_order_number_format="PO-{seq:04d}",
                default_weekly_hours=DEFAULT_WEEKLY_HOURS,
                default_external_lead_days=3,
                response_time_days=0,
                require_qa=False,
            )
        )
        self.planning = planning

    async def get_planning(self) -> AdminPlanningSettings:
        return self.planning


class StaleCounter:
    """The generation counter with its stale mark, in memory."""

    def __init__(self, generation: int = 0, processed: int = 0) -> None:
        self.generation = generation
        self.processed = processed
        self.stale: datetime | None = None
        self.unreadable = False

    async def increment_generation(self) -> int:
        self.generation += 1
        return self.generation

    async def current_generation(self) -> int:
        if self.unreadable:
            raise RuntimeError("Redis unavailable")
        return self.generation

    async def processed_generation(self) -> int:
        return self.processed

    async def mark_processed(self, generation: int) -> None:
        self.processed = generation

    async def mark_stale(self, at: datetime) -> None:
        if self.stale is None:
            self.stale = at

    async def take_stale_since(self) -> datetime | None:
        taken, self.stale = self.stale, None
        return taken

    async def stale_since(self) -> datetime | None:
        return self.stale


class OpenLock:
    def lock(self) -> Any:
        from contextlib import asynccontextmanager

        @asynccontextmanager
        async def held():  # type: ignore[no-untyped-def]
            yield

        return held()


class CountingObserver:
    def __init__(self) -> None:
        self.calls = 0

    async def after_walk(self, outcome: object) -> None:
        self.calls += 1


def _repos(lots: list[ProductionLot], order_repo: FakeOrderRepo) -> SchedulingRepos:
    return SchedulingRepos(
        orders=order_repo,  # type: ignore[arg-type]
        lots=FakeLotRepo(lots),  # type: ignore[arg-type]
        order_items=FakeEmptyRepo(),  # type: ignore[arg-type]
        source_item_demands=FakeEmptyRepo(),  # type: ignore[arg-type]
        source_item_allocations=FakeEmptyRepo(),  # type: ignore[arg-type]
        made_item_allocations=FakeEmptyRepo(),  # type: ignore[arg-type]
        made_item_demands=FakeEmptyRepo(),  # type: ignore[arg-type]
        settings=TenantSettings(),  # type: ignore[arg-type]
    )


def _shop() -> tuple[
    list[ProductionLot], list[ProductionOrder], list[ProductionMachine], list[Any]
]:
    lots = [make_lot(1), make_lot(2), make_lot(3)]
    orders = [
        make_order(1, lot_id=1, machine_id=1, duration_minutes=90, queue_sequence=1),
        make_order(2, lot_id=2, machine_id=1, duration_minutes=45, queue_sequence=2),
        make_order(3, lot_id=3, machine_pool_id=100, duration_minutes=30, queue_sequence=1),
    ]
    return lots, orders, [make_machine(1), make_machine(2)], [make_pool(100, machine_ids=[2])]


def _recompute(
    planning: AdminPlanningSettings,
    *,
    counter: StaleCounter | None = None,
    observer: CountingObserver | None = None,
) -> tuple[RecomputeMachineSchedule, FakeOrderRepo, list[ProductionLot]]:
    lots, orders, machines, pools = _shop()
    order_repo = FakeOrderRepo(orders)
    recompute = RecomputeMachineSchedule(
        _repos(lots, order_repo),
        FakeMachineRepo(machines),  # type: ignore[arg-type]
        FakeCalendarRepo(),  # type: ignore[arg-type]
        PlanningSettingsRepo(planning),  # type: ignore[arg-type]
        FakePoolRepo(pools),  # type: ignore[arg-type]
        uow=FakeUnitOfWork(),  # type: ignore[arg-type]
        generation_counter=counter,  # type: ignore[arg-type]
        recompute_lock=OpenLock() if counter is not None else None,  # type: ignore[arg-type]
        promise_observer=observer,  # type: ignore[arg-type]
    )
    return recompute, order_repo, lots


def _dates(order_repo: FakeOrderRepo) -> dict[int, tuple[Any, Any, Any]]:
    return {
        o.id: (o.planned_start, o.planned_end, o.planned_by_id) for o in order_repo.orders.values()
    }


def _failing(*_args: object) -> EngineDating:
    return EngineDating(None, EngineFailure("deadlock", (1, 2)), 4)


# ── the recompute ────────────────────────────────────────────────────────


async def test_the_recompute_dates_every_order(monkeypatch):
    pin_scheduling_clock(monkeypatch, NOW)
    recompute, order_repo, _lots = _recompute(_planning())

    await recompute.execute_all()

    assert all(start is not None for start, _end, _by in _dates(order_repo).values())


async def test_a_failed_engine_writes_nothing_and_keeps_the_schedule_stale(
    monkeypatch, glados_caplog
):
    pin_scheduling_clock(monkeypatch, NOW)
    monkeypatch.setattr(recompute_machine_schedule, "date_with_engine", _failing)
    marked = NOW - timedelta(minutes=5)
    counter = StaleCounter(generation=3, processed=2)
    counter.stale = marked
    observer = CountingObserver()
    recompute, order_repo, _lots = _recompute(_planning(), counter=counter, observer=observer)
    before = _dates(order_repo)

    with pytest.raises(EngineDatingFailedError) as raised:
        await recompute.walk_covering(3)

    assert raised.value.failure.kind == "deadlock"
    assert _dates(order_repo) == before
    assert observer.calls == 0
    assert counter.stale == marked
    assert counter.processed == 2
    warnings = [r for r in glados_caplog.records if r.levelname == "WARNING"]
    assert any(
        "could not date the schedule (deadlock)" in r.getMessage() and "[1, 2]" in r.getMessage()
        for r in warnings
    )

    # A request of the same generation is not coalesced away, since the
    # generation stays unprocessed, so the mark stays until a walk succeeds.
    with pytest.raises(EngineDatingFailedError):
        await recompute.walk_covering(3)
    assert counter.stale == marked
    assert counter.processed == 2


async def test_a_failed_engine_without_a_stale_mark_marks_the_schedule_stale_now(monkeypatch):
    pin_scheduling_clock(monkeypatch, NOW)
    monkeypatch.setattr(recompute_machine_schedule, "date_with_engine", _failing)
    counter = StaleCounter(generation=1)
    recompute, _orders, _lots = _recompute(_planning(), counter=counter)

    with pytest.raises(EngineDatingFailedError):
        await recompute.walk_covering(None)

    assert counter.stale is not None


# ── the board ────────────────────────────────────────────────────────────


class EngineSpy:
    """Counts the board's engine runs, running the real engine or failing."""

    def __init__(self, *, fail: bool = False) -> None:
        self.calls = 0
        self.fail = fail
        self._real = get_schedule_board.date_with_engine

    def __call__(self, snapshot: Any, budget: float) -> EngineDating:
        self.calls += 1
        if self.fail:
            return _failing()
        return self._real(snapshot, budget)


def _board(
    settings: PlanningSettingsRepo,
    counter: StaleCounter | None,
    machines: list[ProductionMachine],
    orders: list[ProductionOrder] | None = None,
) -> GetScheduleBoard:
    lots, shop_orders, _machines, pools = _shop()
    orders = orders if orders is not None else shop_orders
    return GetScheduleBoard(
        _repos(lots, FakeOrderRepo(orders)),
        FakeMachineRepo(machines),  # type: ignore[arg-type]
        FakeCalendarRepo(),  # type: ignore[arg-type]
        settings,  # type: ignore[arg-type]
        FakePoolRepo(pools),  # type: ignore[arg-type]
        generation_counter=counter,  # type: ignore[arg-type]
    )


async def _read(board: GetScheduleBoard) -> ScheduleBoardResult:
    return await board.execute(date(2026, 1, 5), date(2026, 1, 9))


async def test_the_engine_dates_the_board(monkeypatch):
    pin_scheduling_clock(monkeypatch, NOW)

    board = await _read(
        _board(
            PlanningSettingsRepo(_planning()), StaleCounter(), [make_machine(1), make_machine(2)]
        )
    )

    assert board.engine_failed is False
    assert all(o.planned_start is not None for m in board.machines for o in m.orders)


async def test_the_board_shows_the_stored_dates_when_the_engine_fails(monkeypatch, glados_caplog):
    pin_scheduling_clock(monkeypatch, NOW)
    monkeypatch.setattr(get_schedule_board, "date_with_engine", EngineSpy(fail=True))
    stored_start = datetime(2026, 1, 6, 9, 0, tzinfo=UTC)
    _lots, orders, _machines, _pools = _shop()
    orders[0] = replace(
        orders[0], planned_start=stored_start, planned_end=stored_start + timedelta(minutes=90)
    )

    board = await _read(
        _board(
            PlanningSettingsRepo(_planning()),
            StaleCounter(),
            [make_machine(1), make_machine(2)],
            orders,
        )
    )

    assert board.engine_failed is True
    starts = {o.order_id: o.planned_start for m in board.machines for o in m.orders}
    assert starts[1] == stored_start
    assert starts[2] is None
    assert any("stored dates" in r.getMessage() for r in glados_caplog.records)


def test_the_board_response_carries_the_engines_people_flags():
    order = ScheduleBoardOrderResult(
        order_id=1,
        production_order_number="PO-0001",
        lot_id=1,
        lot_number="L-1",
        project_number="P-1",
        made_item_id=1,
        made_item_part_number="M-1",
        made_item_revision="A",
        quantity=1,
        queue_sequence=1,
        status="queued",
        pinned=True,
        planned_start=None,
        planned_end=None,
        lot_position_sequence=1,
        lot_position_count=1,
        conflicts=[
            ScheduleConflictReason.CREW_OVERLOAD.value,
            ScheduleConflictReason.NO_CREW_HOURS.value,
        ],
    )
    result = ScheduleBoardResult(unassigned=[order])

    response = ScheduleBoardResponse.model_validate(result.model_dump())

    assert response.unassigned[0].conflicts == [
        ScheduleConflictReason.CREW_OVERLOAD,
        ScheduleConflictReason.NO_CREW_HOURS,
    ]
