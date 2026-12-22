"""
A drop on the planning board over HTTP on SQLite: the order moves to the
dropped machine, keeps a pinned window on the dropped day through the walk
that follows, is committed for that day, and the board hands out the edit
version the next drop sends back; a stale edit version answers 409.
"""

from datetime import date
from datetime import timedelta

from sqlalchemy.orm import Session

from src.modules.fulfillment.adapters.outbound.persistence.repositories.production_order_repository import (
    SqlAlchemyProductionOrderRepository,
)
from src.modules.platform.domain.value_objects.permission import Permission
from tests.integration.lifecycle_matrix._shapes import WEB
from tests.integration.test_api_auto_plan_stream import _seed_production_settings  # noqa: F401
from tests.integration.test_api_production_machine_status import _seed_machine
from tests.integration.test_api_production_state_machine import _seed_lot_with_internal_order

PLANNER = [
    Permission.WRITE_PRODUCTION_ORDERS,
    Permission.MANAGE_PRODUCTION_ORDERS,
    Permission.WRITE_PRODUCTION_PLAN,
]


def _working_day() -> date:
    """A weekday at least two days ahead, so every tenant zone has it ahead."""
    day = date.today() + timedelta(days=2)
    while day.weekday() >= 5:
        day += timedelta(days=1)
    return day


def _board_order(board: dict, order_id: int) -> dict:
    return next(
        order
        for machine in board["machines"]
        for order in machine["orders"]
        if order["order_id"] == order_id
    )


async def test_a_drop_pins_the_order_on_the_day_and_a_stale_one_is_refused(
    db: Session, auth_client
) -> None:
    client = await auth_client(permissions=PLANNER)
    _lot, _position, order = await _seed_lot_with_internal_order(db, 1, with_machine=True)
    assert order is not None
    target = await _seed_machine(db, 1, "PLACE-TARGET")
    day = _working_day()

    placed = await client.put(
        f"{WEB}/production-orders/{order.id}/placement",
        json={"machine_id": target.id, "day": day.isoformat(), "expected_edit_version": 0},
    )

    assert placed.status_code == 200, placed.text
    db.expire_all()
    stored = await SqlAlchemyProductionOrderRepository(db).get_by_id(order.id)
    assert stored is not None
    assert (stored.machine_id, stored.pinned, stored.committed_day) == (target.id, True, day)
    board = (
        await client.get(
            f"{WEB}/production-schedule/",
            params={"date_from": date.today().isoformat(), "date_to": day.isoformat()},
        )
    ).json()
    on_board = _board_order(board, order.id)
    assert on_board["pinned"] is True
    assert on_board["committed_day"] == day.isoformat()
    assert on_board["planned_start"].startswith(day.isoformat())
    assert on_board["edit_version"] == stored.edit_version == 1

    stale = await client.put(
        f"{WEB}/production-orders/{order.id}/placement",
        json={"machine_id": target.id, "day": day.isoformat(), "expected_edit_version": 0},
    )

    assert stale.status_code == 409, stale.text
