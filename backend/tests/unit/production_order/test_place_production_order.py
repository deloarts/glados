"""
A drop on the planning board: on a machine or the manual lane it moves the
order there, lays its window from the dropped day's first working moment,
pins it and commits it for that day; on a pool it unpins the order and
gives it back to the scheduler. Only queued orders move, and a day that has
passed or has no working time left is refused. The default calendar works
08:00 to 16:00 UTC on weekdays; 2026-07-20 is a Monday.
"""

from datetime import UTC
from datetime import date
from datetime import datetime
from datetime import tzinfo

import pytest

from src.modules.fulfillment.application.dto.production_order_dto import PlaceProductionOrderCommand
from src.modules.fulfillment.application.services.commitments import Commitments
from src.modules.fulfillment.application.use_cases.production_order.place_production_order import (
    PlaceProductionOrder,
)
from src.modules.fulfillment.domain.entities.production_order import ProductionOrder
from src.modules.fulfillment.domain.errors import MachinePoolArchivedError
from src.modules.fulfillment.domain.errors import ProductionOrderInvalidScheduleError
from src.modules.fulfillment.domain.value_objects.lot_status import LotPositionKind
from src.modules.fulfillment.domain.value_objects.plan_kind import PlanKind
from src.modules.fulfillment.domain.value_objects.production_status import ProductionOrderStatus
from src.modules.platform.domain.exceptions import ConcurrentModificationError
from src.modules.platform.domain.exceptions import InsufficientPermissionsError
from src.modules.platform.domain.value_objects.permission import Permission
from src.shared_kernel.domain.services import clock as clock_module
from tests.factories import make_user
from tests.unit.auto_plan.fakes import MemoryPlanRepo
from tests.unit.auto_plan.fakes import MemoryPromiseRepo
from tests.unit.production_order._helpers import make_lot
from tests.unit.production_order._helpers import make_machine
from tests.unit.production_order._helpers import make_order
from tests.unit.production_order._helpers import make_pool
from tests.unit.production_order._helpers import make_position
from tests.unit.production_order._helpers import make_step
from tests.unit.production_order.fakes import FakeAdminSettingsRepository
from tests.unit.production_order.fakes import FakeLockPlan
from tests.unit.production_order.fakes import FakeMachineCalendarRepository
from tests.unit.production_order.fakes import FakeMachinePoolRepository
from tests.unit.production_order.fakes import FakeProductionLotRepository
from tests.unit.production_order.fakes import FakeProductionMachineRepository
from tests.unit.production_order.fakes import FakeProductionOrderRepository
from tests.unit.production_order.fakes import FakeRecomputeSchedule
from tests.unit.production_order.fakes import FakeUnitOfWork

MONDAY = date(2026, 7, 20)
WEDNESDAY = date(2026, 7, 22)
SATURDAY = date(2026, 7, 25)
PLANNER = make_user(
    permissions=[
        Permission.WRITE_PRODUCTION_ORDERS,
        Permission.MANAGE_PRODUCTION_ORDERS,
        Permission.WRITE_PRODUCTION_PLAN,
    ]
)


class _Clock(datetime):
    current = datetime(2026, 7, 20, 10, 15, tzinfo=UTC)

    @classmethod
    def now(cls, tz: tzinfo | None = None) -> datetime:
        return cls.current


@pytest.fixture(autouse=True)
def clock(monkeypatch: pytest.MonkeyPatch) -> type[_Clock]:
    monkeypatch.setattr(_Clock, "current", datetime(2026, 7, 20, 10, 15, tzinfo=UTC))
    monkeypatch.setattr(clock_module, "datetime", _Clock)
    return _Clock


class _Board:
    """Order #1 on machine 1 and order #2 behind it on machine 2, both of a
    milling position machines 1 and 2 and pool 10 can take, and a manual
    position #2 for order #3 without a machine."""

    def __init__(self, *orders: ProductionOrder) -> None:
        milling = make_position(
            id=1,
            kind=LotPositionKind.INTERNAL,
            steps=[make_step(position_id=1, fabrication_method_id=1)],
        )
        manual = make_position(
            id=2,
            sequence=2,
            kind=LotPositionKind.INTERNAL,
            steps=[make_step(id=2, position_id=2, fabrication_method_requires_machine=False)],
        )
        machines = [
            make_machine(id=1, fabrication_method_ids=[1]),
            make_machine(id=2, fabrication_method_ids=[1]),
        ]
        self.orders = FakeProductionOrderRepository(
            list(orders)
            or [
                make_order(id=1, machine_id=1, lot_position_id=1, queue_sequence=1),
                make_order(id=2, machine_id=2, lot_position_id=1, queue_sequence=1),
                make_order(id=3, machine_id=None, lot_position_id=2, queue_sequence=1),
            ]
        )
        self.plans = MemoryPlanRepo()
        self.recompute = FakeRecomputeSchedule()
        settings = FakeAdminSettingsRepository()
        self.use_case = PlaceProductionOrder(
            self.orders,
            FakeProductionLotRepository([make_lot(positions=[milling, manual])]),
            FakeProductionMachineRepository(machines),
            FakeMachinePoolRepository([make_pool(id=10, machine_ids=[1, 2], machines=machines)]),
            FakeMachineCalendarRepository(),  # type: ignore[arg-type]
            settings,  # type: ignore[arg-type]
            uow=FakeUnitOfWork(),
            lock_plan=FakeLockPlan(),
            commitments=Commitments(
                self.plans,  # type: ignore[arg-type]
                self.orders,  # type: ignore[arg-type]
                MemoryPromiseRepo(),  # type: ignore[arg-type]
                settings,  # type: ignore[arg-type]
            ),
            recompute_schedule=self.recompute,  # type: ignore[arg-type]
        )

    async def place(self, order_id: int, **target: object) -> ProductionOrder:
        await self.use_case.execute(
            PLANNER, order_id, PlaceProductionOrderCommand.model_validate(target)
        )
        return await self.orders.get_by_id(order_id)


async def test_a_drop_on_a_machine_moves_pins_and_commits_the_order_for_the_day() -> None:
    board = _Board()

    order = await board.place(1, machine_id=2, day=WEDNESDAY, expected_edit_version=0)

    assert order.machine_id == 2
    assert order.queue_sequence == 2
    assert (order.planned_start, order.planned_end) == (
        datetime(2026, 7, 22, 8, 0, tzinfo=UTC),
        datetime(2026, 7, 22, 8, 30, tzinfo=UTC),
    )
    assert order.pinned is True
    assert order.planned_by_id == PLANNER.id
    assert order.edit_version == 1
    [plan] = board.plans.plans
    assert plan.kind == PlanKind.AMENDMENT
    assert (order.committed_plan_id, order.committed_day) == (plan.id, WEDNESDAY)
    assert "Placed on machine #2 for 2026-07-22 from machine #1, pinned." in order.changes[-1]
    assert board.orders.queue_locks == [(1, None), (2, None)]
    assert board.recompute.execute_all_calls == 1


async def test_a_drop_on_today_starts_now_and_keeps_the_queue_place_on_its_own_machine() -> None:
    board = _Board()

    order = await board.place(1, machine_id=1, day=MONDAY)

    assert order.queue_sequence == 1
    assert order.planned_start == datetime(2026, 7, 20, 10, 15, tzinfo=UTC)


async def test_a_pinned_order_moves_again_and_a_committed_day_follows_it() -> None:
    board = _Board(
        make_order(id=1, machine_id=1, lot_position_id=1, pinned=True),
    )
    first = await board.place(1, machine_id=1, day=WEDNESDAY)
    assert first.committed_day == WEDNESDAY

    again = await board.place(1, machine_id=2, day=MONDAY)

    assert (again.machine_id, again.committed_day) == (2, MONDAY)


@pytest.mark.parametrize(
    ("day", "now"),
    [
        # The day before today.
        (date(2026, 7, 17), datetime(2026, 7, 20, 10, 15, tzinfo=UTC)),
        # A weekend day, without working time.
        (SATURDAY, datetime(2026, 7, 20, 10, 15, tzinfo=UTC)),
        # Today after the shift ended.
        (MONDAY, datetime(2026, 7, 20, 17, 0, tzinfo=UTC)),
    ],
)
async def test_a_day_that_passed_or_has_no_working_time_left_is_refused(
    clock: type[_Clock], day: date, now: datetime
) -> None:
    clock.current = now
    board = _Board()

    with pytest.raises(ProductionOrderInvalidScheduleError):
        await board.place(1, machine_id=2, day=day)

    assert board.plans.plans == []


async def test_a_drop_on_a_pool_unpins_the_order_and_keeps_its_committed_day() -> None:
    order = make_order(id=1, machine_id=1, lot_position_id=1, pinned=True)
    order.planned_start = datetime(2026, 7, 22, 8, 0, tzinfo=UTC)
    order.planned_end = datetime(2026, 7, 22, 8, 30, tzinfo=UTC)
    order.committed_plan_id = 1
    order.committed_day = WEDNESDAY
    board = _Board(order)

    placed = await board.place(1, machine_pool_id=10)

    assert (placed.machine_id, placed.machine_pool_id) == (None, 10)
    assert placed.pinned is False
    assert (placed.planned_start, placed.planned_end) == (None, None)
    [plan] = board.plans.plans
    assert (placed.committed_plan_id, placed.committed_day) == (plan.id, WEDNESDAY)
    assert "Given back to the scheduler on machine pool #10" in placed.changes[-1]


@pytest.mark.parametrize(("asked", "given"), [(None, 4), (2, 2), (3, 4)])
async def test_an_order_joins_a_queue_at_its_end_or_at_the_free_place_it_asks_for(
    asked: int | None, given: int
) -> None:
    board = _Board(
        make_order(id=1, machine_id=1, lot_position_id=1, queue_sequence=1),
        make_order(id=2, machine_id=None, machine_pool_id=10, lot_position_id=1, queue_sequence=1),
        make_order(id=3, machine_id=None, machine_pool_id=10, lot_position_id=1, queue_sequence=3),
    )

    placed = await board.place(1, machine_pool_id=10, queue_sequence=asked)

    assert placed.queue_sequence == given


async def test_a_provisional_order_given_to_a_pool_stays_provisional() -> None:
    board = _Board()

    placed = await board.place(1, machine_pool_id=10)

    assert placed.committed_plan_id is None
    assert board.plans.plans == []


async def test_manual_work_is_placed_on_the_manual_lane() -> None:
    board = _Board()

    order = await board.place(3, day=WEDNESDAY)

    assert (order.machine_id, order.machine_pool_id, order.pinned) == (None, None, True)
    assert order.planned_start == datetime(2026, 7, 22, 8, 0, tzinfo=UTC)
    assert order.committed_day == WEDNESDAY


async def test_machine_work_is_refused_on_the_manual_lane() -> None:
    board = _Board()

    with pytest.raises(ProductionOrderInvalidScheduleError):
        await board.place(1, day=WEDNESDAY)


@pytest.mark.parametrize(
    "status",
    [
        ProductionOrderStatus.IN_PROGRESS,
        ProductionOrderStatus.PAUSED,
        ProductionOrderStatus.COMPLETED,
        ProductionOrderStatus.CANCELED,
    ],
)
async def test_only_a_queued_order_is_placed(status: ProductionOrderStatus) -> None:
    board = _Board(make_order(id=1, machine_id=1, lot_position_id=1, status=status))

    with pytest.raises(ProductionOrderInvalidScheduleError):
        await board.place(1, machine_id=2, day=WEDNESDAY)


async def test_an_order_changed_since_it_was_read_is_refused() -> None:
    board = _Board()

    with pytest.raises(ConcurrentModificationError):
        await board.place(1, machine_id=2, day=WEDNESDAY, expected_edit_version=3)


async def test_placing_needs_the_right_to_pin() -> None:
    board = _Board()
    writer = make_user(permissions=[Permission.WRITE_PRODUCTION_ORDERS])

    with pytest.raises(InsufficientPermissionsError):
        await board.use_case.execute(
            writer, 1, PlaceProductionOrderCommand(machine_id=2, day=WEDNESDAY)
        )


async def test_placing_needs_the_right_to_commit_the_plan() -> None:
    board = _Board()
    pinner = make_user(
        permissions=[Permission.WRITE_PRODUCTION_ORDERS, Permission.MANAGE_PRODUCTION_ORDERS]
    )

    with pytest.raises(InsufficientPermissionsError):
        await board.use_case.execute(
            pinner, 1, PlaceProductionOrderCommand(machine_id=2, day=WEDNESDAY)
        )
    assert board.plans.plans == []


@pytest.mark.parametrize(
    "target",
    [
        {"machine_id": 2},
        {"machine_pool_id": 10, "day": WEDNESDAY},
        {"machine_id": 2, "machine_pool_id": 10, "day": WEDNESDAY},
    ],
)
def test_a_pool_comes_without_a_day_and_every_other_target_with_one(
    target: dict[str, object],
) -> None:
    with pytest.raises(ValueError):
        PlaceProductionOrderCommand.model_validate(target)


async def test_an_archived_pool_takes_no_order_from_elsewhere(clock: type[_Clock]) -> None:
    board = _Board()
    pool = await board.use_case._pools.get_by_id(10)
    assert pool is not None
    pool.archived = True

    with pytest.raises(MachinePoolArchivedError):
        await board.place(1, machine_pool_id=10)
