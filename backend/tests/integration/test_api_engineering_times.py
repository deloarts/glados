"""
Engineering time over HTTP and what a made item cost with it: the rate of
the day worked is frozen and locked, an entry without one waits for the job,
the amounts are withheld without read:costs, a merge moves the entries, and
only finished lots count for the cost per piece.
"""

from dataclasses import replace
from datetime import UTC
from datetime import date
from datetime import datetime
from datetime import timedelta
from typing import Any
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.catalogue.adapters.outbound.persistence.repositories.made_item_repository import (
    SqlAlchemyMadeItemRepository,
)
from src.modules.fulfillment.adapters.inbound.api.deps.engineering_times import (
    build_cost_engineering_times,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories.made_item_usage_repository import (
    SqlAlchemyMadeItemUsages,
)
from src.modules.platform.domain.value_objects.permission import Permission
from tests.integration import _lifecycle_seed as seed
from tests.integration.repository_reads._graph import Graph

URL = "/api/v1/web/engineering-times"
RATES = "/api/v1/web/cost-rates"
COSTS = "/api/v1/web/production-costs/made-items"
NOW = datetime(2026, 6, 1, 8, 0, tzinfo=UTC)
DAY = date(2026, 5, 4)

pytestmark = pytest.mark.usefixtures("allow_lifecycle_drift")


@pytest.fixture
async def person_id(db: AsyncSession, create_user: Any) -> int:
    """The engineer; the made item, project and supplier rows have the id 1."""
    user = await create_user(username="seeder", email="seeder@example.com")
    graph = Graph(db, user, user)
    assert (await graph.supplier()).id == 1
    assert (await graph.project()).id == 1
    assert (await graph.made_item()).id == 1
    return user.id


@pytest.fixture
async def client(auth_client: Any) -> Any:
    return await auth_client(
        permissions=[Permission.WRITE_MADE_ITEMS, Permission.READ_COSTS, Permission.WRITE_COSTS]
    )


async def _rate(client: Any, start: date, amount: int) -> dict[str, Any]:
    body = {"kind": "engineering_labour", "valid_from": start.isoformat(), "amount": amount}
    created = await client.post(f"{RATES}/", json=body)
    assert created.status_code == 201, created.text
    return created.json()


def _body(person_id: int, day: date = DAY, minutes: int = 90) -> dict[str, Any]:
    return {"person_id": person_id, "worked_on": day.isoformat(), "minutes": minutes}


async def _enter(client: Any, person_id: int, **values: Any) -> dict[str, Any]:
    created = await client.post(f"{URL}/", json={**_body(person_id, **values), "made_item_id": 1})
    assert created.status_code == 201, created.text
    return created.json()


async def test_time_keeps_the_rate_of_its_day(client: Any, person_id: int) -> None:
    used = await _rate(client, DAY - timedelta(days=30), 8000)
    entry = await _enter(client, person_id)
    assert (entry["hourly"], entry["amount"], entry["source"]) == (8000, 12000, "manual")

    await _rate(client, DAY, 9000)
    shorter = await client.put(f"{URL}/{entry['id']}", json=_body(person_id, minutes=60))
    assert shorter.json()["amount"] == 8000, "the same day keeps the rate it has"
    assert (await client.delete(f"{RATES}/{used['id']}")).status_code == 409

    moved = await client.put(
        f"{URL}/{entry['id']}", json=_body(person_id, DAY + timedelta(days=1), 60)
    )
    assert moved.json()["amount"] == 9000, "another day takes its own rate"
    assert (await client.delete(f"{RATES}/{used['id']}")).status_code == 204

    assert (await client.delete(f"{URL}/{entry['id']}")).status_code == 204
    assert (await client.get(f"{URL}/", params={"made_item_id": 1})).json() == []


async def test_time_without_a_rate_waits_for_one(
    client: Any, person_id: int, db: AsyncSession
) -> None:
    entry = await _enter(client, person_id)
    assert (entry["amount"], entry["costs_hidden"]) == (None, False)
    assert await build_cost_engineering_times(db).execute() == 0
    cost = (await client.get(f"{COSTS}/1")).json()["engineering"]
    assert cost == {"minutes": 90, "amount": 0, "uncosted_minutes": 90, "per_piece": None}

    await _rate(client, DAY - timedelta(days=1), 8000)
    assert await build_cost_engineering_times(db).execute() == 1
    [costed] = (await client.get(f"{URL}/", params={"made_item_id": 1})).json()
    assert costed["amount"] == 12000


async def test_what_is_refused(client: Any, person_id: int) -> None:
    future = datetime.now(UTC).date() + timedelta(days=3)
    for body, status in (
        ({**_body(person_id, future), "made_item_id": 1}, 422),
        ({**_body(person_id, minutes=0), "made_item_id": 1}, 422),
        ({**_body(999), "made_item_id": 1}, 404),
        ({**_body(person_id), "made_item_id": 999}, 404),
    ):
        assert (await client.post(f"{URL}/", json=body)).status_code == status, body
    assert (await client.put(f"{URL}/999", json=_body(person_id))).status_code == 404


async def test_amounts_need_read_costs_and_entering_needs_write_made_items(
    auth_client: Any, client: Any, person_id: int
) -> None:
    await _rate(client, DAY, 8000)
    await _enter(client, person_id)
    query = {"made_item_id": 1}

    designer = await auth_client(
        permissions=[Permission.WRITE_MADE_ITEMS], username="designer", email="designer@example.com"
    )
    [seen] = (await designer.get(f"{URL}/", params=query)).json()
    assert (seen["minutes"], seen["hourly"], seen["amount"]) == (90, None, None)
    assert seen["costs_hidden"] is True
    assert (await _enter(designer, person_id))["amount"] is None
    assert (await designer.get(f"{COSTS}/1")).status_code == 403

    reader = await auth_client(
        permissions=[Permission.READ_COSTS], username="reader", email="reader@example.com"
    )
    assert [e["amount"] for e in (await reader.get(f"{URL}/", params=query)).json()] == [
        12000,
        12000,
    ]
    refused = await reader.post(f"{URL}/", json={**_body(person_id), "made_item_id": 1})
    assert refused.status_code == 403

    outsider = await auth_client(
        permissions=[Permission.WRITE_LOTS], username="outsider", email="outsider@example.com"
    )
    assert (await outsider.get(f"{URL}/", params=query)).status_code == 403


async def test_a_merge_moves_the_time(client: Any, person_id: int, db: AsyncSession) -> None:
    items = SqlAlchemyMadeItemRepository(db)
    first = await items.get_by_id(1)
    assert first is not None
    kept = await items.save(
        replace(first, id=0, public_id=uuid4(), revision="1", pdm_file_id=13, processes=[])
    )
    await db.commit()
    entry = await _enter(client, person_id)

    await SqlAlchemyMadeItemUsages(db).merge_engineering_time(1, kept.id)
    await db.commit()

    assert (await client.get(f"{URL}/", params={"made_item_id": 1})).json() == []
    [moved] = (await client.get(f"{URL}/", params={"made_item_id": kept.id})).json()
    assert moved["id"] == entry["id"]


async def test_finished_lots_make_the_cost_per_piece(
    client: Any, person_id: int, db: AsyncSession
) -> None:
    await _rate(client, DAY, 8000)
    await _enter(client, person_id)
    for status, quantity, price in (
        ("completed", 4.0, 1000),
        ("completed", 1.0, 2000),
        ("scrapped", 0.0, 500),
        ("in_progress", 9.0, 7000),
    ):
        lot = await seed.lot(db, status, quantity=quantity)
        at = await seed.position(
            db, lot, "external", "completed", quantity=quantity, quantity_completed=quantity
        )
        order = await seed.order(db, "delivered", ordered_date=NOW)
        await seed.line(db, order, "delivered", at=at, price=price, quantity=2.0)
    await seed.lot(db, "canceled")
    await db.commit()

    cost = (await client.get(f"{COSTS}/1")).json()

    finished = cost["finished"]
    assert (finished["lots"], finished["good_pieces"]) == (3, 5.0)
    assert (finished["external_work"], finished["total"], finished["per_piece"]) == (7000,) * 2 + (
        1400,
    )
    assert (cost["engineering"]["amount"], cost["engineering"]["per_piece"]) == (12000, 2400)
    assert [lot["status"] for lot in cost["lots"]] == [
        "in_progress",
        "scrapped",
        "completed",
        "completed",
    ]
    assert (await client.get(f"{COSTS}/999")).status_code == 404
