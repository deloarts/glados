"""
Deleting a file of an order, or a picture of one of its deliveries, leaves a
line in the order's change log and does not count as an edit of the order.
No database, no HTTP.
"""

from datetime import UTC
from datetime import datetime

import pytest

from src.modules.fulfillment.application.use_cases.order.delete_order_file import DeleteOrderFile
from src.modules.fulfillment.domain.entities.order import Order
from src.modules.fulfillment.domain.entities.order_file import OrderFile
from src.modules.fulfillment.domain.errors import OrderFileNotFoundError
from src.modules.fulfillment.domain.value_objects.order_file_category import OrderFileCategory
from src.modules.platform.domain.value_objects.permission import Permission
from tests.factories import make_user
from tests.unit.order._helpers import FakeUnitOfWork
from tests.unit.order._helpers import make_order


def _file(delivery_id: int | None = None) -> OrderFile:
    return OrderFile(
        id=7,
        order_id=3,
        file_name="invoice.pdf",
        stored_name="stored",
        mime_type="application/pdf",
        size_bytes=10,
        storage_path="orders/3/stored",
        sha256="0" * 64,
        category=OrderFileCategory.GENERAL,
        created=datetime(2026, 1, 2, tzinfo=UTC),
        uploaded_by_user_id=1,
        delivery_id=delivery_id,
    )


class _Files:
    def __init__(self, file: OrderFile) -> None:
        self.rows = {file.id: file}

    async def get_by_id(self, id: int) -> OrderFile | None:
        return self.rows.get(id)

    async def delete(self, file: OrderFile) -> None:
        self.rows.pop(file.id)


class _Orders:
    def __init__(self, files: _Files, *, deleted_while_waiting: bool = False) -> None:
        self.order = make_order(id=3)
        self.saved: list[Order] = []
        self._files = files
        self._deleted_while_waiting = deleted_while_waiting

    async def get_by_id_for_update(self, id: int) -> Order | None:
        if self._deleted_while_waiting:
            self._files.rows.clear()
        return self.order if id == self.order.id else None

    async def save(self, order: Order) -> Order:
        self.saved.append(order)
        return order


async def _delete(orders: _Orders, files: _Files, permission: Permission) -> FakeUnitOfWork:
    uow = FakeUnitOfWork()
    await DeleteOrderFile(
        file_repo=files,  # type: ignore[arg-type]
        storage=None,
        order_repo=orders,  # type: ignore[arg-type]
        uow=uow,
    ).execute(make_user(permissions=[permission]), 7)
    return uow


async def test_deleting_an_order_file_appends_to_the_orders_change_log() -> None:
    files = _Files(_file())
    orders = _Orders(files)

    await _delete(orders, files, Permission.WRITE_ORDERS)

    [saved] = orders.saved
    assert len(saved.changes) == 1
    assert "File 'invoice.pdf' deleted." in saved.changes[0]
    assert saved.changed is not None
    assert files.rows == {}


async def test_deleting_a_delivery_picture_names_the_delivery() -> None:
    files = _Files(_file(delivery_id=12))
    orders = _Orders(files)

    await _delete(orders, files, Permission.RECEIVE_DELIVERIES)

    assert "Picture 'invoice.pdf' of delivery #12 deleted." in orders.saved[0].changes[0]


async def test_deleting_an_order_file_keeps_the_edit_version() -> None:
    files = _Files(_file())
    orders = _Orders(files)
    before = orders.order.edit_version

    await _delete(orders, files, Permission.WRITE_ORDERS)

    assert orders.saved[0].edit_version == before


async def test_a_file_deleted_meanwhile_is_not_recorded_twice() -> None:
    files = _Files(_file())
    orders = _Orders(files, deleted_while_waiting=True)

    with pytest.raises(OrderFileNotFoundError):
        await _delete(orders, files, Permission.WRITE_ORDERS)

    assert orders.saved == []
