"""
What a lot cost over HTTP: its share of a pooled material line, material from
stock at the last price before it was taken, external work with its share of
the order's extra costs, the frozen cost of its production orders, and the
parts nobody knows the price of. The rows are seeded with the stored status
they need, so the lifecycle drift check is waived.
"""

from datetime import UTC
from datetime import datetime
from datetime import timedelta
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.fulfillment.adapters.outbound.persistence.models.order_extra_cost_model import (
    OrderExtraCostOrmModel,
)
from src.modules.fulfillment.adapters.outbound.persistence.models.source_item_allocation_model import (
    SourceItemAllocationOrmModel,
)
from src.modules.platform.domain.value_objects.permission import Permission
from tests.integration import _lifecycle_seed as seed
from tests.integration.repository_reads._graph import Graph

URL = "/api/v1/web/production-costs/lots"
NOW = datetime(2026, 6, 1, 8, 0, tzinfo=UTC)

pytestmark = pytest.mark.usefixtures("allow_lifecycle_drift")


@pytest.fixture
async def item_id(db: AsyncSession, create_user: Any) -> int:
    """A bought item, the lot, project and supplier rows of the seeds have
    the id 1."""
    user = await create_user(username="seeder", email="seeder@example.com")
    graph = Graph(db, user, user)
    assert (await graph.supplier()).id == 1
    assert (await graph.project()).id == 1
    assert (await graph.made_item()).id == 1
    return (await graph.bought_item()).id


@pytest.fixture
async def reader(auth_client: Any) -> Any:
    return await auth_client(permissions=[Permission.READ_COSTS])


async def _extra(db: AsyncSession, order_id: int, kind: str, amount: int, line: int | None) -> None:
    await seed.add(
        db,
        OrderExtraCostOrmModel(
            order_id=order_id, kind=kind, amount=amount, position=1, order_item_id=line
        ),
    )


async def _demand(db: AsyncSession, lot_id: int, item_id: int, quantity: float) -> Any:
    return await seed.source_demand(
        db, "fulfilled", lot_id=lot_id, bought_item_id=item_id, quantity=quantity, unit="pcs"
    )


async def test_a_lot_costs_its_share_of_its_order_lines(
    reader: Any, db: AsyncSession, item_id: int
) -> None:
    lot = await seed.lot(db, "completed", quantity=4.0)
    at = await seed.position(db, lot, "external", "completed", quantity=4.0, quantity_completed=4.0)
    # Ten bars for two lots, of which this one takes four, and shipping.
    material = await seed.order(db, "delivered", ordered_date=NOW)
    bars = await seed.line(
        db, material, "delivered", bought_item_id=item_id, price=1000, quantity_delivered=10.0
    )
    await _extra(db, material.id, "shipping", 500, None)
    demand = await _demand(db, lot.id, item_id, 4.0)
    await seed.source_allocation(db, demand, bars, 4.0)
    # Hardening, with tooling of its own, half of the order's value.
    external = await seed.order(db, "delivered", ordered_date=NOW)
    hardening = await seed.line(
        db, external, "delivered", at=at, price=250, quantity=4.0, quantity_delivered=4.0
    )
    other = await seed.line(
        db, external, "delivered", bought_item_id=item_id, price=1000, quantity=1.0
    )
    await _extra(db, external.id, "shipping", 300, None)
    await _extra(db, external.id, "packaging", 70, hardening.id)
    await _extra(db, external.id, "discount", 100, other.id)
    await db.commit()

    answer = await reader.get(f"{URL}/{lot.id}")

    assert answer.status_code == 200, answer.text
    cost = answer.json()
    assert cost["material"] == 4 * 1000 + 200
    assert cost["external_work"] == 4 * 250 + 150 + 70
    assert (cost["machine"], cost["labour"], cost["missing"]) == (0, 0, 0)
    assert cost["total"] == 5420
    assert (cost["good_pieces"], cost["per_piece"], cost["estimated"]) == (4.0, 1355, False)
    assert {p["order_item_id"] for p in cost["purchases"]} == {bars.id, hardening.id}


async def test_stock_takes_the_last_price_before_it_was_taken(
    reader: Any, db: AsyncSession, item_id: int
) -> None:
    lot = await seed.lot(db, "in_progress")
    await seed.position(db, lot, "internal", "in_progress")
    for days, price, status in (
        (-20, 800, "delivered"),
        (-10, 900, "delivered"),
        (-5, 7777, "canceled"),
        (+5, 2000, "delivered"),
    ):
        order = await seed.order(db, status)
        await seed.line(
            db,
            order,
            status,
            bought_item_id=item_id,
            price=price,
            ordered_date=NOW + timedelta(days=days),
        )
    demand = await _demand(db, lot.id, item_id, 3.0)
    await seed.add(
        db,
        SourceItemAllocationOrmModel(
            demand_item_id=demand.id, source="stock", quantity=3.0, created_at=NOW
        ),
    )
    await db.commit()

    cost = (await reader.get(f"{URL}/{lot.id}")).json()

    assert cost["material"] == 2700
    assert [p["basis"] for p in cost["purchases"]] == ["last_price"]
    assert cost["estimated"] is True
    assert cost["per_piece"] is None, "nothing is finished yet"


async def test_an_unknown_price_is_named_and_never_zero(
    reader: Any, db: AsyncSession, item_id: int
) -> None:
    lot = await seed.lot(db, "in_progress", source_made_item_id=1)
    at = await seed.position(db, lot, "mixed", "in_progress")
    await seed.production_order(db, at, "completed", quantity=5.0)
    order = await seed.order(db, "ordered", ordered_date=NOW)
    await seed.line(db, order, "ordered", at=at, price=None, quantity=5.0)
    demand = await _demand(db, lot.id, item_id, 1.0)
    await seed.add(
        db,
        SourceItemAllocationOrmModel(
            demand_item_id=demand.id, source="stock", quantity=1.0, created_at=NOW
        ),
    )
    await db.commit()

    cost = (await reader.get(f"{URL}/{lot.id}")).json()

    assert sorted(p["basis"] for p in cost["purchases"]) == ["made_item", "no_price", "no_purchase"]
    assert all(p["amount"] is None for p in cost["purchases"])
    assert (cost["missing"], cost["uncosted_orders"], cost["total"]) == (3, 1, 0)


async def test_what_is_not_ordered_or_was_canceled_costs_nothing(
    reader: Any, db: AsyncSession, item_id: int
) -> None:
    lot = await seed.lot(db, "planned")
    at = await seed.position(db, lot, "external", "pending")
    order = await seed.order(db, "draft")
    await seed.line(db, order, "canceled", at=at, price=100, canceled_at=NOW)
    await seed.line(db, order, "pending", at=at, price=100)
    await db.commit()

    assert (await reader.get(f"{URL}/{lot.id}")).json()["purchases"] == []
    assert (await reader.get(f"{URL}/999")).status_code == 404


async def test_a_lot_cost_needs_the_permission(auth_client: Any, db: AsyncSession) -> None:
    lot = await seed.lot(db, "planned")
    await db.commit()
    outsider = await auth_client(permissions=[Permission.WRITE_LOTS])

    assert (await outsider.get(f"{URL}/{lot.id}")).status_code == 403
