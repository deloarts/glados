"""
Manual edits of a committed order amend its commitment: a reorder and a
reassign record the order's new place under an amendment plan and keep its
committed day, a window the planner sets commits the order for the window's
day, and a provisional order stays provisional.
"""

from datetime import UTC
from datetime import date
from datetime import datetime

from src.modules.fulfillment.application.dto.production_order_dto import (
    ReassignProductionOrderMachineCommand,
)
from src.modules.fulfillment.application.dto.production_order_dto import (
    ReorderProductionOrdersCommand,
)
from src.modules.fulfillment.application.dto.production_order_dto import (
    UpdateProductionOrderCommand,
)
from src.modules.fulfillment.application.services.commitments import Commitments
from src.modules.fulfillment.application.use_cases.production_order.reassign_production_order_machine import (
    ReassignProductionOrderMachine,
)
from src.modules.fulfillment.application.use_cases.production_order.reorder_production_orders import (
    ReorderProductionOrders,
)
from src.modules.fulfillment.application.use_cases.production_order.update_production_order import (
    UpdateProductionOrder,
)
from src.modules.fulfillment.domain.entities.production_order import ProductionOrder
from src.modules.fulfillment.domain.value_objects.lot_status import LotPositionKind
from src.modules.fulfillment.domain.value_objects.plan_kind import PlanKind
from src.modules.platform.domain.value_objects.permission import Permission
from tests.factories import make_user
from tests.unit.auto_plan.fakes import MemoryPlanRepo
from tests.unit.auto_plan.fakes import MemoryPromiseRepo
from tests.unit.production_order._helpers import make_lot
from tests.unit.production_order._helpers import make_machine
from tests.unit.production_order._helpers import make_order
from tests.unit.production_order._helpers import make_position
from tests.unit.production_order._helpers import make_step
from tests.unit.production_order.fakes import FakeAdminSettingsRepository
from tests.unit.production_order.fakes import FakeEventBus
from tests.unit.production_order.fakes import FakeLockPlan
from tests.unit.production_order.fakes import FakeProductionLotRepository
from tests.unit.production_order.fakes import FakeProductionMachineRepository
from tests.unit.production_order.fakes import FakeProductionOrderRepository
from tests.unit.production_order.fakes import FakeUnitOfWork

MONDAY = date(2026, 7, 20)
ACTOR = make_user(
    permissions=[Permission.WRITE_PRODUCTION_ORDERS, Permission.MANAGE_PRODUCTION_ORDERS]
)


def _committed(order: ProductionOrder) -> ProductionOrder:
    order.committed_plan_id = 1
    order.committed_day = MONDAY
    return order


def _commitments(order_repo: FakeProductionOrderRepository) -> tuple[Commitments, MemoryPlanRepo]:
    plans = MemoryPlanRepo()
    commitments = Commitments(
        plans,  # type: ignore[arg-type]
        order_repo,  # type: ignore[arg-type]
        MemoryPromiseRepo(),  # type: ignore[arg-type]
        FakeAdminSettingsRepository(),  # type: ignore[arg-type]
    )
    return commitments, plans


async def test_a_reorder_amends_the_committed_orders_that_moved() -> None:
    order_repo = FakeProductionOrderRepository(
        [
            _committed(make_order(id=1, machine_id=1, queue_sequence=1)),
            make_order(id=2, machine_id=1, queue_sequence=2),
        ]
    )
    commitments, plans = _commitments(order_repo)
    use_case = ReorderProductionOrders(
        order_repo,
        event_bus=FakeEventBus(),
        uow=FakeUnitOfWork(),
        lock_plan=FakeLockPlan(),
        commitments=commitments,
    )

    await use_case.execute(
        ACTOR, machine_id=1, cmd=ReorderProductionOrdersCommand(ordered_production_order_ids=[2, 1])
    )

    [plan] = plans.plans
    assert plan.kind == PlanKind.AMENDMENT
    assert [(e.production_order_id, e.queue_sequence) for e in plan.entries] == [(1, 2)]
    moved, provisional = await order_repo.get_by_id(1), await order_repo.get_by_id(2)
    assert (moved.committed_plan_id, moved.committed_day) == (plan.id, MONDAY)
    assert provisional.committed_plan_id is None


async def test_a_reassign_amends_the_order_and_keeps_its_day() -> None:
    step = make_step(position_id=1, fabrication_method_id=1)
    position = make_position(id=1, quantity=10.0, kind=LotPositionKind.INTERNAL, steps=[step])
    order_repo = FakeProductionOrderRepository(
        [_committed(make_order(id=1, machine_id=1, lot_position_id=1))]
    )
    commitments, plans = _commitments(order_repo)
    use_case = ReassignProductionOrderMachine(
        order_repo,
        FakeProductionLotRepository([make_lot(positions=[position])]),
        FakeProductionMachineRepository(
            [
                make_machine(id=1, fabrication_method_ids=[1]),
                make_machine(id=2, fabrication_method_ids=[1]),
            ]
        ),
        event_bus=FakeEventBus(),
        uow=FakeUnitOfWork(),
        lock_plan=FakeLockPlan(),
        commitments=commitments,
    )

    await use_case.execute(
        ACTOR, production_order_id=1, cmd=ReassignProductionOrderMachineCommand(machine_id=2)
    )

    [plan] = plans.plans
    assert [(e.production_order_id, e.machine_id) for e in plan.entries] == [(1, 2)]
    order = await order_repo.get_by_id(1)
    assert (order.committed_plan_id, order.committed_day) == (plan.id, MONDAY)


async def test_a_window_commits_a_committed_order_for_the_window_day() -> None:
    order_repo = FakeProductionOrderRepository([_committed(make_order(id=1))])
    commitments, plans = _commitments(order_repo)
    use_case = UpdateProductionOrder(
        order_repo, uow=FakeUnitOfWork(), lock_plan=FakeLockPlan(), commitments=commitments
    )

    await use_case.execute(
        ACTOR,
        production_order_id=1,
        cmd=UpdateProductionOrderCommand(
            planned_start=datetime(2026, 7, 22, 8, tzinfo=UTC),
            planned_end=datetime(2026, 7, 22, 10, tzinfo=UTC),
        ),
    )

    [plan] = plans.plans
    order = await order_repo.get_by_id(1)
    assert (order.committed_plan_id, order.committed_day) == (plan.id, date(2026, 7, 22))


async def test_a_window_leaves_a_provisional_order_provisional() -> None:
    order_repo = FakeProductionOrderRepository([make_order(id=1)])
    commitments, plans = _commitments(order_repo)
    use_case = UpdateProductionOrder(
        order_repo, uow=FakeUnitOfWork(), lock_plan=FakeLockPlan(), commitments=commitments
    )

    await use_case.execute(
        ACTOR,
        production_order_id=1,
        cmd=UpdateProductionOrderCommand(
            planned_start=datetime(2026, 7, 22, 8, tzinfo=UTC),
            planned_end=datetime(2026, 7, 22, 10, tzinfo=UTC),
        ),
    )

    assert plans.plans == []
    assert (await order_repo.get_by_id(1)).committed_plan_id is None
