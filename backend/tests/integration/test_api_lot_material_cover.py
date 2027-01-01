"""
How many pieces of its first position a lot may make from the material that
arrived: the shares of every demand of the lot count, a demand in metres
covers the share of the lot that arrived of it, a demand a user marked
fulfilled covers the rest, and a supplier who shares the position brings his
own material. Runs through the HTTP API on the test database, with the drift
check at the end.
"""

from collections.abc import Awaitable
from collections.abc import Callable
from datetime import UTC
from datetime import datetime

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.fulfillment.adapters.outbound.persistence.repositories.order_repository.order import (
    SqlAlchemyOrderRepository,
)
from src.modules.fulfillment.domain.entities.order import Order
from src.modules.fulfillment.domain.value_objects.order_status import OrderStatus
from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.value_objects.permission import Permission
from tests.integration.repository_reads._graph import Graph
from tests.integration.repository_reads._graph import make
from tests.integration.test_api_external_first_step_material import _PERMISSIONS
from tests.integration.test_api_external_first_step_material import _first_position_url
from tests.integration.test_api_external_first_step_material import _in_house
from tests.integration.test_api_external_first_step_material import _routed_made_item
from tests.integration.test_api_external_first_step_material import _set_first_step_rule
from tests.integration.test_api_external_first_step_material import _to_supplier
from tests.integration.test_api_external_first_step_material import owner  # noqa: F401
from tests.integration.test_api_external_first_step_material import project_id  # noqa: F401
from tests.integration.test_api_lot_source_approval import _create_lot
from tests.integration.test_api_lot_source_approval import _demands_for_lot
from tests.integration.test_api_lot_source_approval import _get_lot
from tests.integration.test_api_lot_source_approval import _make_source_item
from tests.integration.test_api_lot_source_approval import _role_client

# Autouse: seeds the made-items and production settings CreateLot reads.
from tests.integration.test_api_lot_source_approval import _seed_settings  # noqa: F401

WEB = "/api/v1/web"
LOTS = f"{WEB}/production-lots"
ORDERS = f"{WEB}/production-orders"
DEMANDS = f"{WEB}/source-item-demands"
DELIVER = f"{WEB}/bought-items-allocations/order-item"

# Makes a draft order and returns its id and its supplier's id.
NewOrder = Callable[[], Awaitable[tuple[int, int]]]


@pytest.fixture
async def client(create_user) -> httpx.AsyncClient:
    client, _ = await _role_client(
        create_user,
        "planner",
        [
            *_PERMISSIONS,
            Permission.WRITE_ALLOCATIONS,
            Permission.RECEIVE_DELIVERIES,
            Permission.WRITE_DEMAND_ITEMS,
            Permission.MANAGE_DEMAND_ITEMS,
            Permission.MANAGE_PRODUCTION_ORDERS,
        ],
    )
    return client


@pytest.fixture
async def new_order(db: AsyncSession) -> NewOrder:
    """Makes draft orders of one supplier."""
    graph = await Graph.seed(db)
    supplier = await graph.supplier()
    made: list[int] = []

    async def create() -> tuple[int, int]:
        order = await SqlAlchemyOrderRepository(db).save(
            make(
                Order,
                order_number=f"O-COV-{len(made) + 1}",
                status=OrderStatus.DRAFT,
                creator_id=graph.uid,
                supplier_id=supplier.id,
            )
        )
        await db.commit()
        made.append(order.id)
        return order.id, supplier.id

    return create


@pytest.fixture
async def lot(
    db: AsyncSession,
    client: httpx.AsyncClient,
    owner: User,  # noqa: F811
    project_id: int,  # noqa: F811
) -> dict:
    """A lot of 100 made in house, with its demand for 100 pcs."""
    made_item_id = await _routed_made_item(db, client, owner.id, first_external=False)
    created = await _create_lot(client, made_item_id, project_id, quantity=100.0)
    return await _get_lot(client, created["id"])


async def _demand(client: httpx.AsyncClient, demand_id: int) -> dict:
    resp = await client.get(f"{DEMANDS}/{demand_id}")
    assert resp.status_code == 200, resp.text
    return dict(resp.json())


async def _edit_demand(client: httpx.AsyncClient, demand_id: int, **changes: object) -> None:
    demand = await _demand(client, demand_id)
    keys = ("quantity", "unit", "items_per_unit", "high_priority", "notify_on_delivery", "note")
    resp = await client.put(
        f"{DEMANDS}/{demand_id}", json={key: demand[key] for key in keys} | changes
    )
    assert resp.status_code == 200, resp.text


async def _receive(
    client: httpx.AsyncClient,
    new_order: NewOrder,
    lot_id: int,
    arrived: float,
    *,
    ordered: float | None = None,
) -> None:
    """Orders the live demand of the lot, whole or `ordered`, and receives
    `arrived` of it."""
    lot = await _get_lot(client, lot_id)
    demand = await _demand(client, lot["input_demand_id"])
    order_id, supplier_id = await new_order()
    quantity = ordered if ordered is not None else demand["quantity"]
    line = await client.post(
        f"{WEB}/orders/{order_id}/items",
        json={
            "order_id": order_id,
            "supplier_id": supplier_id,
            "project_id": lot["project_id"],
            "source_item_id": demand["source_item_id"],
            "quantity": quantity,
            "unit": demand["unit"],
            "source_demand_allocations": [{"demand_item_id": demand["id"], "quantity": quantity}],
        },
    )
    assert line.status_code == 201, line.text
    await _deliver(client, order_id, line.json()["id"], arrived)


async def _deliver(client: httpx.AsyncClient, order_id: int, line_id: int, quantity: float) -> None:
    placed = await client.put(f"{WEB}/orders/{order_id}/items/{line_id}/mark-ordered")
    assert placed.status_code == 200, placed.text
    booked = await client.put(f"{DELIVER}/{line_id}/deliver", params={"quantity": quantity})
    assert booked.status_code == 200, booked.text


async def _first_position(client: httpx.AsyncClient, lot_id: int) -> dict:
    return min((await _get_lot(client, lot_id))["positions"], key=lambda p: p["sequence"])


async def _order_of_first_position(client: httpx.AsyncClient, lot_id: int) -> dict:
    position = await _first_position(client, lot_id)
    resp = await client.get(f"{ORDERS}/", params={"lot_id": lot_id})
    assert resp.status_code == 200, resp.text
    return next(o for o in resp.json()["items"] if o["lot_position_id"] == position["id"])


async def _book(client: httpx.AsyncClient, order_id: int, quantity: float) -> httpx.Response:
    today = datetime.now(UTC).date().isoformat()
    return await client.post(
        f"{ORDERS}/{order_id}/completions",
        json={"quantity": quantity, "completion_date": today},
    )


async def _start(client: httpx.AsyncClient, lot_id: int) -> int:
    order = await _order_of_first_position(client, lot_id)
    resp = await client.post(f"{ORDERS}/{order['id']}/start", json={})
    assert resp.status_code == 200, resp.text
    return int(order["id"])


async def _switch_source(client: httpx.AsyncClient, lot_id: int, source_item_id: int) -> None:
    lot = await _get_lot(client, lot_id)
    resp = await client.put(
        f"{LOTS}/{lot_id}/material-source",
        json={
            "source_item_id": source_item_id,
            "confirm_replace_demand": True,
            "expected_edit_version": lot["edit_version"],
        },
    )
    assert resp.status_code == 200, resp.text


async def test_the_material_of_the_old_source_still_counts_after_a_switch(
    db: AsyncSession,
    client: httpx.AsyncClient,
    owner: User,  # noqa: F811
    lot: dict,
    new_order: NewOrder,
) -> None:
    await _receive(client, new_order, lot["id"], 60)
    await _switch_source(client, lot["id"], await _make_source_item(db, owner.id, suffix="new"))
    await _receive(client, new_order, lot["id"], 40)
    await _in_house(client, lot, 100)

    order_id = await _start(client, lot["id"])

    booked = await _book(client, order_id, 100)
    assert booked.status_code == 200, booked.text


async def test_the_old_material_can_be_used_before_the_new_one_arrives(
    db: AsyncSession,
    client: httpx.AsyncClient,
    owner: User,  # noqa: F811
    lot: dict,
    new_order: NewOrder,
) -> None:
    await _receive(client, new_order, lot["id"], 60)
    await _switch_source(client, lot["id"], await _make_source_item(db, owner.id, suffix="new"))
    await _in_house(client, lot, 100)

    order = await _order_of_first_position(client, lot["id"])
    assert order["waiting_on_raw_material"] is False
    order_id = await _start(client, lot["id"])

    assert (await _book(client, order_id, 61)).status_code == 422
    assert (await _book(client, order_id, 60)).status_code == 200


async def test_a_demand_in_metres_covers_the_share_that_arrived(
    client: httpx.AsyncClient, lot: dict, new_order: NewOrder
) -> None:
    await _edit_demand(client, lot["input_demand_id"], quantity=3, unit="m")
    await _receive(client, new_order, lot["id"], 1.5, ordered=3)
    await _in_house(client, lot, 100)
    order_id = await _start(client, lot["id"])

    assert (await _book(client, order_id, 51)).status_code == 422
    assert (await _book(client, order_id, 50)).status_code == 200


async def test_scrapped_pieces_used_their_share_of_a_measured_material(
    client: httpx.AsyncClient, lot: dict, new_order: NewOrder
) -> None:
    await _edit_demand(client, lot["input_demand_id"], quantity=3, unit="m")
    await _receive(client, new_order, lot["id"], 1.5, ordered=3)
    await _in_house(client, lot, 100)
    order_id = await _start(client, lot["id"])
    current = await _get_lot(client, lot["id"])
    order = await _order_of_first_position(client, lot["id"])

    scrapped = await client.post(
        f"{ORDERS}/{order_id}/scrap",
        json={
            "quantity": 10,
            "reason": "material_defect",
            "create_replacement": False,
            "expected_edit_version": order["edit_version"],
            "expected_lot_edit_version": current["edit_version"],
        },
    )

    assert scrapped.status_code == 200, scrapped.text
    assert (await _book(client, order_id, 41)).status_code == 422
    assert (await _book(client, order_id, 40)).status_code == 200


async def test_a_demand_marked_fulfilled_by_hand_covers_the_lot(
    client: httpx.AsyncClient, lot: dict, new_order: NewOrder
) -> None:
    await _receive(client, new_order, lot["id"], 60)
    fulfilled = await client.put(
        f"{DEMANDS}/{lot['input_demand_id']}/status", params={"new_status": "fulfilled"}
    )
    assert fulfilled.status_code == 200, fulfilled.text
    await _in_house(client, lot, 100)

    order_id = await _start(client, lot["id"])

    assert (await _book(client, order_id, 100)).status_code == 200


async def test_a_demand_in_pieces_cut_to_what_arrived_covers_only_that(
    client: httpx.AsyncClient, lot: dict, new_order: NewOrder
) -> None:
    await _receive(client, new_order, lot["id"], 60, ordered=60)
    await _edit_demand(client, lot["input_demand_id"], quantity=60)
    await _in_house(client, lot, 100)
    order_id = await _start(client, lot["id"])

    assert (await _book(client, order_id, 61)).status_code == 422
    assert (await _book(client, order_id, 60)).status_code == 200


async def _share_with_supplier(
    client: httpx.AsyncClient, lot: dict, new_order: NewOrder, *, ours: float
) -> tuple[int, int]:
    """The first position made in house for `ours` pieces and by a supplier
    for the rest, as (order id, line id) of the supplier."""
    await _in_house(client, lot, ours)
    order_id, _ = await new_order()
    position = await _to_supplier(client, lot, order_id, quantity=100 - ours)
    assert position["kind"] == "mixed"
    return order_id, position["order_item_id"]


@pytest.mark.parametrize("supplier_first", [True, False])
async def test_both_shares_of_a_position_are_booked_whole(
    client: httpx.AsyncClient, lot: dict, new_order: NewOrder, supplier_first: bool
) -> None:
    supplier_order, line = await _share_with_supplier(client, lot, new_order, ours=60)
    assert (await _demand(client, lot["input_demand_id"]))["quantity"] == 60
    await _receive(client, new_order, lot["id"], 60)
    order_id = await _start(client, lot["id"])

    if supplier_first:
        await _deliver(client, supplier_order, line, 40)
    booked = await _book(client, order_id, 60)
    assert booked.status_code == 200, booked.text
    if not supplier_first:
        await _deliver(client, supplier_order, line, 40)

    assert (await _first_position(client, lot["id"]))["quantity_completed"] == 100


async def test_the_supplier_delivers_before_our_material_arrived(
    client: httpx.AsyncClient, lot: dict, new_order: NewOrder
) -> None:
    supplier_order, line = await _share_with_supplier(client, lot, new_order, ours=60)

    await _deliver(client, supplier_order, line, 40)

    assert (await _first_position(client, lot["id"]))["quantity_completed"] == 40
    refused = await client.post(
        f"{ORDERS}/{(await _order_of_first_position(client, lot['id']))['id']}/start", json={}
    )
    assert refused.status_code == 422, refused.text


async def test_turning_the_rule_off_demands_the_material_of_a_shared_position(
    client: httpx.AsyncClient, lot: dict, new_order: NewOrder
) -> None:
    await _share_with_supplier(client, lot, new_order, ours=60)
    assert (await _demand(client, lot["input_demand_id"]))["quantity"] == 60

    await _set_first_step_rule(client, False)

    assert (await _demand(client, lot["input_demand_id"]))["quantity"] == 100


async def test_turning_the_rule_off_demands_the_rest_when_the_material_is_there(
    client: httpx.AsyncClient, lot: dict, new_order: NewOrder
) -> None:
    await _share_with_supplier(client, lot, new_order, ours=60)
    await _receive(client, new_order, lot["id"], 60)

    await _set_first_step_rule(client, False)

    assert await _demands(client, lot["id"]) == [("fulfilled", 60.0), ("open", 40.0)]


async def _demands(client: httpx.AsyncClient, lot_id: int) -> list[tuple[str, float]]:
    items = (await _demands_for_lot(client, lot_id))["items"]
    return sorted((d["status"], d["quantity"]) for d in items)


async def test_a_supplier_dropping_out_demands_the_rest_of_the_material(
    client: httpx.AsyncClient, lot: dict, new_order: NewOrder
) -> None:
    await _share_with_supplier(client, lot, new_order, ours=60)
    await _receive(client, new_order, lot["id"], 60)

    dropped = await client.delete(f"{_first_position_url(lot)}/assign")

    assert dropped.status_code == 204, dropped.text
    assert await _demands(client, lot["id"]) == [("fulfilled", 60.0), ("open", 40.0)]


async def test_a_shared_position_after_a_switch_demands_only_what_is_missing(
    db: AsyncSession,
    client: httpx.AsyncClient,
    owner: User,  # noqa: F811
    lot: dict,
    new_order: NewOrder,
) -> None:
    await _receive(client, new_order, lot["id"], 60)
    await _switch_source(client, lot["id"], await _make_source_item(db, owner.id, suffix="new"))

    await _share_with_supplier(client, lot, new_order, ours=90)

    assert await _demands(client, lot["id"]) == [("fulfilled", 100.0), ("open", 30.0)]


async def test_a_measured_demand_keeps_its_quantity_when_the_position_is_shared(
    client: httpx.AsyncClient, lot: dict, new_order: NewOrder
) -> None:
    await _edit_demand(client, lot["input_demand_id"], quantity=3, unit="m")

    await _share_with_supplier(client, lot, new_order, ours=60)

    assert (await _demand(client, lot["input_demand_id"]))["quantity"] == 3


async def _lose_at_receipt(
    client: httpx.AsyncClient, line: int, *, accepted: float, lost: float
) -> None:
    booked = await client.put(
        f"{DELIVER}/{line}/deliver",
        params={"quantity": accepted},
        json={
            "quantity_rejected": lost,
            "rejection_reason": "transport_damage",
            "rejection_outcome": "lost",
            "create_replacement": False,
        },
    )
    assert booked.status_code == 200, booked.text


async def test_pieces_lost_at_the_receipt_leave_our_share_as_it_is(
    client: httpx.AsyncClient, lot: dict, new_order: NewOrder
) -> None:
    supplier_order, line = await _share_with_supplier(client, lot, new_order, ours=60)
    placed = await client.put(f"{WEB}/orders/{supplier_order}/items/{line}/mark-ordered")
    assert placed.status_code == 200, placed.text

    await _lose_at_receipt(client, line, accepted=35, lost=5)

    assert (await _first_position(client, lot["id"]))["quantity"] == 95
    assert (await _demand(client, lot["input_demand_id"]))["quantity"] == 60


@pytest.mark.parametrize(
    ("in_house_first", "provided"), [(True, False), (False, False), (False, True)]
)
async def test_a_loss_at_the_receipt_uses_our_material_once_with_the_rule_off(
    client: httpx.AsyncClient, lot: dict, new_order: NewOrder, in_house_first: bool, provided: bool
) -> None:
    await _set_first_step_rule(client, False)
    supplier_order, line = await _share_with_supplier(client, lot, new_order, ours=40)
    await _receive(client, new_order, lot["id"], 100)
    order_id = await _start(client, lot["id"])
    placed = await client.put(f"{WEB}/orders/{supplier_order}/items/{line}/mark-ordered")
    assert placed.status_code == 200, placed.text

    if provided:
        sent = await client.post(
            f"{_first_position_url(lot)}/provisions",
            json={"quantity": 60, "provision_date": datetime.now(UTC).date().isoformat()},
        )
        assert sent.status_code == 201, sent.text
    if in_house_first:
        assert (await _book(client, order_id, 40)).status_code == 200
    await _lose_at_receipt(client, line, accepted=20, lost=20)
    assert (await _first_position(client, lot["id"]))["quantity"] == 80
    rest = await client.put(f"{DELIVER}/{line}/deliver", params={"quantity": 20})
    assert rest.status_code == 200, rest.text
    if not in_house_first:
        booked = await _book(client, order_id, 40)
        assert booked.status_code == 200, booked.text

    assert (await _first_position(client, lot["id"]))["quantity_completed"] == 80


async def test_a_second_switch_demands_only_what_is_still_missing(
    db: AsyncSession,
    client: httpx.AsyncClient,
    owner: User,  # noqa: F811
    lot: dict,
    new_order: NewOrder,
) -> None:
    await _receive(client, new_order, lot["id"], 40)
    await _switch_source(client, lot["id"], await _make_source_item(db, owner.id, suffix="b"))
    await _switch_source(client, lot["id"], await _make_source_item(db, owner.id, suffix="c"))

    live = await _demand(client, (await _get_lot(client, lot["id"]))["input_demand_id"])

    assert live["quantity"] == 60


async def test_the_receipts_of_both_sources_are_listed(
    db: AsyncSession,
    client: httpx.AsyncClient,
    owner: User,  # noqa: F811
    lot: dict,
    new_order: NewOrder,
) -> None:
    await _receive(client, new_order, lot["id"], 60)
    await _switch_source(client, lot["id"], await _make_source_item(db, owner.id, suffix="new"))
    await _receive(client, new_order, lot["id"], 40)

    receipts = await client.get(f"{LOTS}/{lot['id']}/material-receipts")

    assert receipts.status_code == 200, receipts.text
    assert [r["quantity"] for r in receipts.json()] == [60, 40]
