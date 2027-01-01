"""
What happens to a piece at an inspection is a quality decision: recording a
result, scrapping a piece and reversing a result need write:inspections
there, on top of the permission the action needs everywhere. No database, no
HTTP.
"""

from types import SimpleNamespace

import pytest

from src.modules.catalogue.domain.value_objects.step_role import StepRole
from src.modules.fulfillment.application.dto.production_order_dto import (
    ScrapProductionPiecesCommand,
)
from src.modules.fulfillment.application.use_cases.production_order.reverse_production_order_completion import (
    ReverseProductionOrderCompletion,
)
from src.modules.fulfillment.application.use_cases.production_order.scrap_production_pieces import (
    ScrapProductionPieces,
)
from src.modules.fulfillment.domain.entities.lot_position import LotPosition
from src.modules.fulfillment.domain.errors import CompletionNotFoundError
from src.modules.fulfillment.domain.errors import InspectionPermissionRequiredError
from src.modules.fulfillment.domain.errors import OperatorSelectionRequiredError
from src.modules.fulfillment.domain.services.production_order_rules import inspection_step_for
from src.modules.fulfillment.domain.value_objects.lot_status import LotPositionKind
from src.modules.fulfillment.domain.value_objects.production_status import ProductionOrderStatus
from src.modules.platform.domain.exceptions import InsufficientPermissionsError
from src.modules.platform.domain.value_objects.permission import Permission
from tests.factories import make_user
from tests.unit.production_lot._helpers import NoLotCreation
from tests.unit.production_lot.fakes import FakeMadeItemAllocationRepository
from tests.unit.production_lot.fakes import FakeMadeItemDemandRepository
from tests.unit.production_lot.fakes import disposition_collaborators
from tests.unit.production_order._helpers import make_lot
from tests.unit.production_order._helpers import make_order
from tests.unit.production_order._helpers import make_position
from tests.unit.production_order._helpers import make_step
from tests.unit.production_order.fakes import FakeEventBus
from tests.unit.production_order.fakes import FakeProductionLotRepository
from tests.unit.production_order.fakes import FakeProductionOrderInterruptionRepository
from tests.unit.production_order.fakes import FakeProductionOrderRepository
from tests.unit.production_order.fakes import FakeUnitOfWork
from tests.unit.production_order.fakes import production_order_reconciler


def _position(role: StepRole) -> LotPosition:
    step = make_step(
        id=1,
        fabrication_method_id=None if role == StepRole.INSPECTION else 1,
        role=role,
        inspection_method_id=1 if role == StepRole.INSPECTION else None,
        inspection_method_name="Visual" if role == StepRole.INSPECTION else None,
    )
    return make_position(id=1, kind=LotPositionKind.INTERNAL, steps=[step])


class _Shop:
    """One running order of 10 on a position with the given step."""

    def __init__(self, role: StepRole) -> None:
        lot = make_lot(positions=[_position(role)])
        lot.source_made_item_id = 99
        self.lots = FakeProductionLotRepository([lot])
        self.orders = FakeProductionOrderRepository(
            [
                make_order(
                    id=1,
                    lot_position_id=1,
                    quantity=10.0,
                    status=ProductionOrderStatus.IN_PROGRESS,
                )
            ]
        )
        self.bus = FakeEventBus()
        self.uow = FakeUnitOfWork()
        self.reconciler = production_order_reconciler(self.orders, self.lots, self.bus)

    def scrap(self) -> ScrapProductionPieces:
        return ScrapProductionPieces(
            self.orders,
            self.lots,
            event_bus=self.bus,
            uow=self.uow,
            made_item_demand_repo=FakeMadeItemDemandRepository(),
            made_item_allocation_repo=FakeMadeItemAllocationRepository(),
            create_lot=NoLotCreation(),
            reconciler=self.reconciler,
            interruption_repo=FakeProductionOrderInterruptionRepository(self.orders.orders),
            **disposition_collaborators(),
        )

    def reverse(self) -> ReverseProductionOrderCompletion:
        return ReverseProductionOrderCompletion(
            self.orders,
            self.lots,
            SimpleNamespace(),  # type: ignore[arg-type]
            SimpleNamespace(),  # type: ignore[arg-type]
            uow=self.uow,
            event_bus=self.bus,
            reconciler=self.reconciler,
        )


_SCRAP = ScrapProductionPiecesCommand(
    production_order_id=1, quantity=1.0, reason="other", create_replacement=False
)


def test_the_step_is_returned_to_an_inspector_and_none_without_an_inspection() -> None:
    inspector = make_user(permissions=[Permission.WRITE_INSPECTIONS])
    worker = make_user(permissions=[])

    step = inspection_step_for(inspector, _position(StepRole.INSPECTION), "record a result")

    assert step is not None and step.role == StepRole.INSPECTION
    assert inspection_step_for(worker, _position(StepRole.FABRICATION), "record a result") is None


async def test_scrap_at_an_inspection_position_needs_write_inspections() -> None:
    shop = _Shop(StepRole.INSPECTION)
    worker = make_user(permissions=[Permission.WRITE_PRODUCTION_ORDERS])

    with pytest.raises(InspectionPermissionRequiredError, match="scrap pieces at an inspection"):
        await shop.scrap().execute(worker, _SCRAP)

    assert await shop.orders.get_completions(1) == []
    assert not shop.uow.committed


async def test_scrap_at_an_inspection_position_with_the_permission_books() -> None:
    shop = _Shop(StepRole.INSPECTION)
    inspector = make_user(
        permissions=[Permission.WRITE_PRODUCTION_ORDERS, Permission.WRITE_INSPECTIONS]
    )

    await shop.scrap().execute(inspector, _SCRAP)

    [row] = await shop.orders.get_completions(1)
    assert (row.quantity, row.quantity_rejected) == (1.0, 1.0)


async def test_scrap_at_a_fabrication_position_needs_no_inspection_permission() -> None:
    shop = _Shop(StepRole.FABRICATION)
    worker = make_user(permissions=[Permission.WRITE_PRODUCTION_ORDERS])

    await shop.scrap().execute(worker, _SCRAP)

    assert len(await shop.orders.get_completions(1)) == 1


async def test_a_shared_account_at_an_inspection_learns_of_the_permission_first() -> None:
    """Naming an operator would not help an account that may not decide here."""
    shop = _Shop(StepRole.INSPECTION)
    terminal = make_user(permissions=[Permission.WRITE_PRODUCTION_ORDERS], is_shared_account=True)

    with pytest.raises(InspectionPermissionRequiredError):
        await shop.scrap().execute(terminal, _SCRAP)

    allowed = make_user(
        permissions=[Permission.WRITE_PRODUCTION_ORDERS, Permission.WRITE_INSPECTIONS],
        is_shared_account=True,
    )
    with pytest.raises(OperatorSelectionRequiredError):
        await shop.scrap().execute(allowed, _SCRAP)


async def test_reversal_at_an_inspection_needs_write_inspections() -> None:
    planner = make_user(permissions=[Permission.MANAGE_PRODUCTION_ORDERS])
    lead = make_user(
        permissions=[Permission.MANAGE_PRODUCTION_ORDERS, Permission.WRITE_INSPECTIONS]
    )

    with pytest.raises(InspectionPermissionRequiredError, match="reverse a result"):
        await _Shop(StepRole.INSPECTION).reverse().execute(planner, 1, 5, "Miscounted")

    # Past the permission, to the completion, which this order does not have.
    with pytest.raises(CompletionNotFoundError):
        await _Shop(StepRole.INSPECTION).reverse().execute(lead, 1, 5, "Miscounted")


async def test_reversal_at_a_fabrication_position_needs_only_manage() -> None:
    planner = make_user(permissions=[Permission.MANAGE_PRODUCTION_ORDERS])

    with pytest.raises(CompletionNotFoundError):
        await _Shop(StepRole.FABRICATION).reverse().execute(planner, 1, 5, "Miscounted")


async def test_reversal_without_manage_is_refused_before_the_order_is_read() -> None:
    shop = _Shop(StepRole.INSPECTION)

    async def _boom(id: int) -> None:
        raise AssertionError("the order was read before the permission check")

    shop.orders.get_by_id = _boom  # type: ignore[method-assign,assignment]
    inspector = make_user(permissions=[Permission.WRITE_INSPECTIONS])

    with pytest.raises(InsufficientPermissionsError) as refused:
        await shop.reverse().execute(inspector, 1, 5, "Miscounted")

    assert not isinstance(refused.value, InspectionPermissionRequiredError)
