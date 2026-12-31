"""
Pieces recorded as handed to the supplier of an external step come back
through the receipt of its order line: in parts, less the ones lost there,
and beside the pieces the shop makes itself. The supplier never brings back
more than the step before made available.
"""

from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from tests.integration.test_api_lifecycle_scenarios import DELIVER_URL
from tests.integration.test_api_lifecycle_scenarios import LOTS
from tests.integration.test_api_lifecycle_scenarios import WEB
from tests.integration.test_api_lifecycle_scenarios import Shop
from tests.integration.test_api_mixed_position_draws_input_once import _mixed_shop
from tests.integration.test_api_mixed_position_draws_input_once import _provide
from tests.integration.test_api_production_order_reconciled import _seed_production_settings  # noqa: F401


async def _ordered_line(shop: Shop, position_id: int) -> int:
    line = await shop.made_line(position_id)
    placed = await shop.client.put(f"{WEB}/orders/{shop.order_id}/items/{line}/mark-ordered")
    assert placed.status_code == 200, placed.text
    return line


async def _external_shop(
    db: AsyncSession, auth_client: Any, *, made: float = 10.0
) -> tuple[Shop, int, int]:
    """Position 1 completes `made` of 10, position 2 is with a supplier, as
    (shop, position 2, its ordered line)."""
    shop = await Shop.open(db, auth_client, extra_positions=1)
    first, second = await shop.positions()
    _started, done = await shop.run(await shop.production_order(first, 10.0, 1), made)
    assert done.status_code == 200, done.text
    assigned = await shop.assign_external(second)
    assert assigned.status_code < 300, assigned.text
    return shop, second, await _ordered_line(shop, second)


async def _completed(shop: Shop, position_id: int) -> float:
    lot = (await shop.client.get(f"{LOTS}/{shop.floor.lot_id}")).json()
    return float(next(p for p in lot["positions"] if p["id"] == position_id)["quantity_completed"])


@pytest.mark.parametrize("receipts", [[10.0], [6.0, 4.0]])
async def test_all_pieces_handed_over_can_be_received(
    db: AsyncSession, auth_client: Any, receipts: list[float]
) -> None:
    shop, second, line = await _external_shop(db, auth_client)
    provided = await _provide(shop, second, 10)
    assert provided.status_code == 201, provided.text

    for quantity in receipts:
        received = await shop.deliver(line, quantity)
        assert received.status_code == 200, received.text

    assert await _completed(shop, second) == 10


async def test_the_supplier_brings_back_no_more_than_the_step_before_made(
    db: AsyncSession, auth_client: Any
) -> None:
    shop, second, line = await _external_shop(db, auth_client, made=6.0)
    assert (await _provide(shop, second, 6)).status_code == 201

    too_many = await shop.deliver(line, 7)
    the_rest = await shop.deliver(line, 6)

    assert too_many.status_code == 422, too_many.text
    assert too_many.json()["code"] == "LotPositionOverflowError"
    assert the_rest.status_code == 200, the_rest.text


async def test_the_supplier_share_comes_back_beside_the_pieces_made_in_house(
    db: AsyncSession, auth_client: Any
) -> None:
    shop, second, order_id = await _mixed_shop(db, auth_client)
    line = await _ordered_line(shop, second)
    assert (await _provide(shop, second, 5)).status_code == 201
    _started, done = await shop.run(order_id, 5.0)
    assert done.status_code == 200, done.text

    received = await shop.deliver(line, 5)

    assert received.status_code == 200, received.text
    assert await _completed(shop, second) == 10


async def test_the_rest_comes_back_after_a_piece_was_lost_at_the_supplier(
    db: AsyncSession, auth_client: Any
) -> None:
    shop, second, line = await _external_shop(db, auth_client)
    assert (await _provide(shop, second, 10)).status_code == 201

    first = await shop.client.put(
        f"{DELIVER_URL}/{line}/deliver",
        params={"quantity": 5},
        json={
            "quantity_rejected": 1,
            "rejection_reason": "transport_damage",
            "rejection_outcome": "lost",
            "create_replacement": False,
        },
    )
    rest = await shop.deliver(line, 4)

    assert first.status_code == 200, first.text
    lot = (await shop.client.get(f"{LOTS}/{shop.floor.lot_id}")).json()
    assert lot["quantity"] == 9
    assert rest.status_code == 200, rest.text
    assert await _completed(shop, second) == 9
