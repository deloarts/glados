"""
Deleting a measurement report of a production order: the last one stays while
the order has results booked under a method that requires evidence, and every
delete is recorded on the lot's timeline. No database, no HTTP.
"""

from datetime import UTC
from datetime import date
from datetime import datetime

import pytest

from src.modules.catalogue.domain.value_objects.step_role import StepRole
from src.modules.fulfillment.application.use_cases.production_order.delete_production_order_file import (
    DeleteProductionOrderFile,
)
from src.modules.fulfillment.domain.entities.production_order_completion import (
    ProductionOrderCompletion,
)
from src.modules.fulfillment.domain.entities.production_order_file import ProductionOrderFile
from src.modules.fulfillment.domain.errors import LastMeasurementReportError
from src.modules.fulfillment.domain.errors import ProductionOrderFileNotFoundError
from src.modules.fulfillment.domain.value_objects.lot_event_type import LotEventType
from src.modules.fulfillment.domain.value_objects.lot_status import LotPositionKind
from src.modules.fulfillment.domain.value_objects.production_order_file_category import (
    ProductionOrderFileCategory,
)
from src.modules.fulfillment.domain.value_objects.production_status import ProductionOrderStatus
from src.modules.platform.domain.value_objects.permission import Permission
from tests.factories import make_user
from tests.unit.production_order._helpers import make_lot
from tests.unit.production_order._helpers import make_order
from tests.unit.production_order._helpers import make_position
from tests.unit.production_order._helpers import make_step
from tests.unit.production_order.fakes import FakeProductionLotRepository
from tests.unit.production_order.fakes import FakeProductionOrderFileRepository
from tests.unit.production_order.fakes import FakeProductionOrderRepository
from tests.unit.production_order.fakes import FakeUnitOfWork

_INSPECTOR = make_user(id=2, permissions=[Permission.WRITE_INSPECTIONS])


def _file(id: int) -> ProductionOrderFile:
    return ProductionOrderFile(
        id=id,
        production_order_id=1,
        file_name=f"report-{id}.pdf",
        stored_name=f"report-{id}",
        mime_type="application/pdf",
        size_bytes=1234,
        storage_path=f"production_orders/1/{id}",
        sha256="ab" * 32,
        category=ProductionOrderFileCategory.MEASUREMENT_REPORT,
        created=datetime(2026, 1, 2, 9, 30, tzinfo=UTC),
        uploaded_by_user_id=5,
    )


def _completion(id: int, quantity: float) -> ProductionOrderCompletion:
    return ProductionOrderCompletion(
        id=id,
        production_order_id=1,
        quantity=quantity,
        quantity_accepted=quantity,
        quantity_rejected=0.0,
        completion_date=date(2026, 1, 2),
        note=None,
        operator_id=2,
        recorded_by_id=2,
        created=datetime(2026, 1, 2, 10, 0, tzinfo=UTC),
    )


class _Shop:
    def __init__(
        self, files: list[ProductionOrderFile], booked: list[float], requires_evidence: bool = True
    ) -> None:
        step = make_step(
            id=1,
            fabrication_method_id=None,
            role=StepRole.INSPECTION,
            inspection_method_id=1,
            inspection_method_name="Measurement",
            inspection_method_requires_evidence=requires_evidence,
        )
        position = make_position(id=1, kind=LotPositionKind.INTERNAL, steps=[step])
        self.lots = FakeProductionLotRepository([make_lot(id=1, positions=[position])])
        order = make_order(
            id=1, lot_position_id=1, quantity=10.0, status=ProductionOrderStatus.IN_PROGRESS
        )
        order.completions = [_completion(i, quantity) for i, quantity in enumerate(booked, start=1)]
        self.orders = FakeProductionOrderRepository([order])
        self.files = FakeProductionOrderFileRepository(files)
        self.uow = FakeUnitOfWork()

    async def delete(self, file_id: int) -> None:
        await DeleteProductionOrderFile(
            file_repo=self.files,
            storage=None,
            order_repo=self.orders,
            lot_repo=self.lots,
            uow=self.uow,
        ).execute(_INSPECTOR, file_id)

    async def left(self) -> list[int]:
        return [f.id for f in await self.files.get_by_item_id(1)]


async def test_deleting_the_only_report_of_a_booked_inspection_is_refused() -> None:
    shop = _Shop([_file(1)], booked=[4.0])

    with pytest.raises(LastMeasurementReportError):
        await shop.delete(1)

    assert await shop.left() == [1]
    assert await shop.lots.get_events(1) == []
    assert not shop.uow.committed


async def test_deleting_one_of_two_reports_is_allowed_and_recorded_on_the_lot() -> None:
    shop = _Shop([_file(1), _file(2)], booked=[4.0])

    await shop.delete(1)

    assert await shop.left() == [2]
    [event] = await shop.lots.get_events(1)
    assert event.event_type == LotEventType.EVIDENCE_FILE_DELETED
    assert (event.lot_id, event.entity, event.entity_id) == (1, "order", 1)
    assert "report-1.pdf" in event.summary
    assert event.payload == {
        "file_id": 1,
        "file_name": "report-1.pdf",
        "sha256": "ab" * 32,
        "size_bytes": 1234,
        "uploaded_by_user_id": 5,
        "uploaded_at": "2026-01-02T09:30:00+00:00",
    }
    assert shop.uow.committed


@pytest.mark.parametrize(
    ("booked", "requires_evidence"),
    [([], True), ([4.0, -4.0], True), ([4.0], False)],
    ids=["nothing-booked", "fully-reversed", "method-without-evidence"],
)
async def test_the_only_report_may_go_while_no_result_needs_it(
    booked: list[float], requires_evidence: bool
) -> None:
    shop = _Shop([_file(1)], booked=booked, requires_evidence=requires_evidence)

    await shop.delete(1)

    assert await shop.left() == []


async def test_a_file_deleted_meanwhile_answers_not_found() -> None:
    """The second of two deletes waits for the order's lock and then finds
    the row gone."""
    shop = _Shop([_file(1), _file(2)], booked=[4.0])
    lock = shop.orders.lock_for_update

    async def _other_delete_commits_first(ids: list[int]) -> None:
        await lock(ids)
        await shop.files.delete(_file(1))

    shop.orders.lock_for_update = _other_delete_commits_first  # type: ignore[method-assign]

    with pytest.raises(ProductionOrderFileNotFoundError):
        await shop.delete(1)

    assert await shop.left() == [2]


async def test_the_second_of_the_last_two_reports_stays() -> None:
    """Both deletes are asked for while two reports are there; the one that
    waited for the lock counts again."""
    shop = _Shop([_file(1), _file(2)], booked=[4.0])
    lock = shop.orders.lock_for_update

    async def _other_delete_commits_first(ids: list[int]) -> None:
        await lock(ids)
        await shop.files.delete(_file(1))

    shop.orders.lock_for_update = _other_delete_commits_first  # type: ignore[method-assign]

    with pytest.raises(LastMeasurementReportError):
        await shop.delete(2)
