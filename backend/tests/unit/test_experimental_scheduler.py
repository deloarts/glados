"""
The experimental scheduler mode: the constructive engine dates the
recompute and the board in place of the walk.

Without crews the engine dates exactly as the walk does, so the recompute
persists the walk's fields. A failed engine run writes nothing, keeps the
schedule stale with its generation unprocessed, logs a warning and tells
Auto-Plan through walk_failed. The board names who dated it, falls back to
the walk when the engine fails, and caches the engine's dating per
generation, minute, mode and people setting. The writers of what only the
engine reads request a recompute in the experimental mode only, and the
baseline is stamped with the scheduler of the last successful recompute.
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
from src.modules.fulfillment.application.dto.production_schedule_dto import AutoPlanCommand
from src.modules.fulfillment.application.dto.production_schedule_dto import ScheduleBoardOrderResult
from src.modules.fulfillment.application.dto.production_schedule_dto import ScheduleBoardResult
from src.modules.fulfillment.application.services.schedule_recompute_helpers import PeopleRecompute
from src.modules.fulfillment.application.services.scheduling_context import SchedulingRepos
from src.modules.fulfillment.application.use_cases.production_schedule import get_schedule_board
from src.modules.fulfillment.application.use_cases.production_schedule import (
    recompute_machine_schedule,
)
from src.modules.fulfillment.application.use_cases.production_schedule.board_engine_cache import (
    board_engine_cache,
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
from src.modules.fulfillment.domain.value_objects.plan_kind import SchedulerMode
from src.modules.fulfillment.domain.value_objects.schedule_conflict import ScheduleConflictReason
from tests.unit._scheduling_clock import pin_scheduling_clock
from tests.unit._tenant_settings import TenantSettings
from tests.unit.auto_plan._helpers import DEFAULT_WEEKLY_HOURS
from tests.unit.auto_plan._helpers import SYSTEM_ACTOR
from tests.unit.auto_plan._helpers import build_auto_plan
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


def _planning(
    mode: SchedulerMode = SchedulerMode.EXPERIMENTAL, plan_with_people: bool = True
) -> AdminPlanningSettings:
    return AdminPlanningSettings(
        id=1,
        commit_horizon_working_days=5,
        plan_retention_days=400,
        booking_quality_since=datetime(2026, 1, 1, tzinfo=UTC),
        scheduler_mode=mode,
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


class DaterRecord:
    def __init__(self, recorded: str | None = None) -> None:
        self.recorded = recorded

    async def record_dated_by(self, dated_by: str) -> None:
        self.recorded = dated_by

    async def dated_by(self) -> str | None:
        return self.recorded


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
    dater: DaterRecord | None = None,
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
        dater_record=dater,  # type: ignore[arg-type]
    )
    return recompute, order_repo, lots


def _dates(order_repo: FakeOrderRepo) -> dict[int, tuple[Any, Any, Any]]:
    return {
        o.id: (o.planned_start, o.planned_end, o.planned_by_id) for o in order_repo.orders.values()
    }


def _failing(*_args: object) -> EngineDating:
    return EngineDating(None, EngineFailure("deadlock", (1, 2)), 4)


@pytest.fixture(autouse=True)
def _clear_board_cache():
    board_engine_cache.clear()
    yield
    board_engine_cache.clear()


# ── the recompute ────────────────────────────────────────────────────────


async def test_without_crews_the_engine_persists_exactly_the_walks_fields(monkeypatch):
    pin_scheduling_clock(monkeypatch, NOW)
    walk, walked, _ = _recompute(_planning(SchedulerMode.CURRENT))
    engine_dater = DaterRecord()
    engine, engined, _ = _recompute(_planning(), dater=engine_dater)

    await walk.execute_all()
    await engine.execute_all()

    assert _dates(engined) == _dates(walked)
    assert all(start is not None for start, _end, _by in _dates(engined).values())
    assert engine_dater.recorded == "engine"


async def test_the_current_mode_records_the_walk_as_the_dater(monkeypatch):
    pin_scheduling_clock(monkeypatch, NOW)
    dater = DaterRecord("engine")
    recompute, _orders, _lots = _recompute(_planning(SchedulerMode.CURRENT), dater=dater)

    await recompute.execute_all()

    assert dater.recorded == "walk"


async def test_a_failed_engine_writes_nothing_and_keeps_the_schedule_stale(
    monkeypatch, glados_caplog
):
    pin_scheduling_clock(monkeypatch, NOW)
    monkeypatch.setattr(recompute_machine_schedule, "date_with_engine", _failing)
    marked = NOW - timedelta(minutes=5)
    counter = StaleCounter(generation=3, processed=2)
    counter.stale = marked
    observer = CountingObserver()
    dater = DaterRecord("walk")
    recompute, order_repo, _lots = _recompute(
        _planning(), counter=counter, observer=observer, dater=dater
    )
    before = _dates(order_repo)

    with pytest.raises(EngineDatingFailedError) as raised:
        await recompute.walk_covering(3)

    assert raised.value.failure.kind == "deadlock"
    assert _dates(order_repo) == before
    assert observer.calls == 0
    assert counter.stale == marked
    assert counter.processed == 2
    assert dater.recorded == "walk"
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


async def test_auto_plan_completes_in_experimental_mode(monkeypatch):
    pin_scheduling_clock(monkeypatch, NOW)
    auto_plan, orders = build_auto_plan(
        [make_lot(1)], [make_order(1, lot_id=1, machine_id=1)], [make_machine(1)]
    )
    auto_plan._recompute._settings = PlanningSettingsRepo(_planning())

    result = await auto_plan.execute(SYSTEM_ACTOR, AutoPlanCommand())

    assert result.walk_failed is False
    assert orders.orders[1].planned_start is not None


async def test_auto_plan_answers_walk_failed_when_the_engine_fails(monkeypatch, glados_caplog):
    pin_scheduling_clock(monkeypatch, NOW)
    monkeypatch.setattr(recompute_machine_schedule, "date_with_engine", _failing)
    auto_plan, _orders = build_auto_plan(
        [make_lot(1)], [make_order(1, lot_id=1, machine_id=1)], [make_machine(1)]
    )
    auto_plan._recompute._settings = PlanningSettingsRepo(_planning())

    result = await auto_plan.execute(SYSTEM_ACTOR, AutoPlanCommand())

    assert result.walk_failed is True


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
    settings: PlanningSettingsRepo, counter: StaleCounter | None, machines: list[ProductionMachine]
) -> GetScheduleBoard:
    lots, orders, _machines, pools = _shop()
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


async def test_the_board_names_the_scheduler_that_dated_it(monkeypatch):
    pin_scheduling_clock(monkeypatch, NOW)
    machines = [make_machine(1), make_machine(2)]

    current = await _read(
        _board(PlanningSettingsRepo(_planning(SchedulerMode.CURRENT)), None, machines)
    )
    engine = await _read(_board(PlanningSettingsRepo(_planning()), StaleCounter(), machines))

    assert (current.dated_by, current.engine_failed) == ("walk", False)
    assert (engine.dated_by, engine.engine_failed) == ("engine", False)
    starts = lambda board: [o.planned_start for m in board.machines for o in m.orders]  # noqa: E731
    assert starts(engine) == starts(current)


async def test_the_walk_dates_the_board_when_the_engine_fails(monkeypatch, glados_caplog):
    pin_scheduling_clock(monkeypatch, NOW)
    monkeypatch.setattr(get_schedule_board, "date_with_engine", EngineSpy(fail=True))

    board = await _read(
        _board(
            PlanningSettingsRepo(_planning()), StaleCounter(), [make_machine(1), make_machine(2)]
        )
    )

    assert (board.dated_by, board.engine_failed) == ("walk", True)
    assert all(o.planned_start is not None for m in board.machines for o in m.orders)
    assert any("schedule board" in r.getMessage() for r in glados_caplog.records)


async def test_the_board_cache_keys_on_generation_minute_mode_and_people(monkeypatch):
    clock = {"now": NOW}
    for module in (get_schedule_board, recompute_machine_schedule):
        monkeypatch.setattr(module, "now_utc", lambda: clock["now"])
    spy = EngineSpy()
    monkeypatch.setattr(get_schedule_board, "date_with_engine", spy)
    settings = PlanningSettingsRepo(_planning())
    counter = StaleCounter(generation=7)
    board = _board(settings, counter, [make_machine(1), make_machine(2)])

    await _read(board)
    clock["now"] = NOW + timedelta(seconds=30)
    await _read(board)
    assert spy.calls == 1, "a read in the same minute and generation hits the cache"

    counter.generation = 8
    await _read(board)
    assert spy.calls == 2, "a new generation misses"

    clock["now"] = NOW + timedelta(minutes=1)
    await _read(board)
    assert spy.calls == 3, "a new minute misses"

    settings.planning = replace(settings.planning, plan_with_people=False)
    await _read(board)
    assert spy.calls == 4, "the people setting is part of the key"

    settings.planning = replace(settings.planning, scheduler_mode=SchedulerMode.CURRENT)
    current = await _read(board)
    assert spy.calls == 4, "the current mode bypasses the engine and the cache"
    assert current.dated_by == "walk"


async def test_an_unreadable_generation_bypasses_the_cache(monkeypatch):
    pin_scheduling_clock(monkeypatch, NOW)
    spy = EngineSpy()
    monkeypatch.setattr(get_schedule_board, "date_with_engine", spy)
    counter = StaleCounter()
    counter.unreadable = True
    board = _board(PlanningSettingsRepo(_planning()), counter, [make_machine(1), make_machine(2)])

    await _read(board)
    await _read(board)

    assert spy.calls == 2


async def test_a_cache_hit_reads_the_machines_it_dated(monkeypatch):
    """Creating a machine draws no generation, so a hit must not read a new
    machine against the cached calendars."""
    pin_scheduling_clock(monkeypatch, NOW)
    machines = [make_machine(1), make_machine(2)]
    board = _board(PlanningSettingsRepo(_planning()), StaleCounter(), machines)

    first = await _read(board)
    machines.append(make_machine(3))
    second = await _read(board)

    assert [m.machine_id for m in second.machines] == [m.machine_id for m in first.machines]


async def test_a_failed_engine_run_is_cached(monkeypatch):
    pin_scheduling_clock(monkeypatch, NOW)
    spy = EngineSpy(fail=True)
    monkeypatch.setattr(get_schedule_board, "date_with_engine", spy)
    board = _board(PlanningSettingsRepo(_planning()), StaleCounter(), [make_machine(1)])

    first = await _read(board)
    second = await _read(board)

    assert spy.calls == 1
    assert first.engine_failed and second.engine_failed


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
    result = ScheduleBoardResult(unassigned=[order], dated_by="engine")

    response = ScheduleBoardResponse.model_validate(result.model_dump())

    assert response.unassigned[0].conflicts == [
        ScheduleConflictReason.CREW_OVERLOAD,
        ScheduleConflictReason.NO_CREW_HOURS,
    ]
    assert response.dated_by == "engine"


# ── the writers ──────────────────────────────────────────────────────────


class CountingRecompute:
    def __init__(self) -> None:
        self.calls = 0

    async def execute_all(self) -> object:
        self.calls += 1
        return None


@pytest.mark.parametrize(
    ("mode", "expected"),
    [(SchedulerMode.CURRENT, 0), (SchedulerMode.SHADOW, 0), (SchedulerMode.EXPERIMENTAL, 1)],
)
async def test_people_writes_request_a_recompute_in_experimental_mode_only(mode, expected):
    recompute = CountingRecompute()

    await PeopleRecompute(recompute, PlanningSettingsRepo(_planning(mode))).execute_all()  # type: ignore[arg-type]

    assert recompute.calls == expected
