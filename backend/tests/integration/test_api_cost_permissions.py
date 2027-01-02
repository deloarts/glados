"""
Costs over HTTP for people with and without read:costs and write:costs. The
prices are numbers that occur nowhere else, so their absence from the raw
answer shows that no field carries them, under any name.
"""

from typing import Any

import httpx
import pytest

from src.modules.platform.const import API_WEB
from src.modules.platform.domain.value_objects.permission import Permission
from tests.integration._edit_versions import line_version
from tests.integration._edit_versions import order_version
from tests.integration.repository_reads._graph import Graph

ORDERS = f"{API_WEB}/orders"
RFQ = f"{API_WEB}/quote-requests"
PRICE = 7919
SHIPPING = 104729
OFFERED = 15485863
SECRETS = (str(PRICE), str(SHIPPING), str(OFFERED), "1047.29")

ORDERING = [Permission.WRITE_ORDERS, Permission.MANAGE_ORDERS]


@pytest.fixture
async def graph(db: Any, create_user: Any) -> Graph:
    user = await create_user(username="creator", email="creator@example.com")
    other = await create_user(username="receiver", email="receiver@example.com")
    return Graph(db, user, other)


@pytest.fixture
async def buyer(auth_client: Any) -> httpx.AsyncClient:
    return await auth_client(
        username="buyer",
        email="buyer@example.com",
        permissions=[*ORDERING, Permission.READ_COSTS, Permission.WRITE_COSTS],
    )


@pytest.fixture
async def clerk(auth_client: Any) -> httpx.AsyncClient:
    """Writes orders, but may not see what they cost."""
    return await auth_client(username="clerk", email="clerk@example.com", permissions=ORDERING)


def _line(graph_ids: tuple[int, int], order_id: int, **fields: Any) -> dict[str, Any]:
    supplier_id, project_id = graph_ids
    return {
        "order_id": order_id,
        "supplier_id": supplier_id,
        "project_id": project_id,
        "virtual_name": "Bracket",
        "quantity": 1,
        "unit": "pcs",
        **fields,
    }


@pytest.fixture
async def ids(graph: Graph) -> tuple[int, int]:
    return (await graph.supplier()).id, (await graph.project()).id


@pytest.fixture
async def priced(buyer: httpx.AsyncClient, ids: tuple[int, int]) -> tuple[int, int]:
    """An order with a priced line and a shipping cost."""
    order_id = (await buyer.post(f"{ORDERS}/", json={"supplier_id": ids[0]})).json()["id"]
    added = await buyer.post(f"{ORDERS}/{order_id}/items", json=_line(ids, order_id, price=PRICE))
    assert added.status_code == 201, added.text
    costs = await buyer.put(
        f"{ORDERS}/{order_id}/extra-costs",
        json={
            "costs": [{"kind": "shipping", "amount": SHIPPING}],
            "expected_edit_version": await order_version(buyer, order_id),
        },
    )
    assert costs.status_code == 200, costs.text
    return order_id, added.json()["id"]


async def test_no_answer_about_an_order_carries_a_hidden_cost(
    buyer: httpx.AsyncClient, clerk: httpx.AsyncClient, ids: tuple[int, int], priced: Any
) -> None:
    order_id, _ = priced
    paths = [
        f"{ORDERS}/",
        f"{ORDERS}/{order_id}",
        f"{ORDERS}/{order_id}/changelog",
        f"{API_WEB}/todo/sources",
        f"{API_WEB}/projects/{ids[1]}/summary",
        f"{API_WEB}/dashboard/summary",
    ]
    for path in paths:
        answer = await clerk.get(path)
        assert answer.status_code == 200, answer.text
        assert not [s for s in SECRETS if s in answer.text], path

    order = (await clerk.get(f"{ORDERS}/{order_id}")).json()
    assert order["costs_hidden"] is True
    assert order["items"][0]["costs_hidden"] is True
    assert order["net_total"] is None
    assert (await clerk.get(f"{API_WEB}/dashboard/summary")).json()["spend"] is None
    summary = (await clerk.get(f"{API_WEB}/projects/{ids[1]}/summary")).json()
    assert summary["total_ordered_cost"] is None
    assert summary["order_count"] == 1
    assert "Extra costs changed." in (await clerk.get(f"{ORDERS}/{order_id}/changelog")).text

    seen = (await buyer.get(f"{ORDERS}/{order_id}")).json()
    assert seen["costs_hidden"] is False
    assert seen["net_total"] == PRICE + SHIPPING
    assert "1047.29" in (await buyer.get(f"{ORDERS}/{order_id}/changelog")).text


async def test_a_save_without_the_permission_keeps_the_price(
    buyer: httpx.AsyncClient, clerk: httpx.AsyncClient, priced: Any
) -> None:
    order_id, line_id = priced
    url = f"{ORDERS}/{order_id}/items/{line_id}"
    body = {"quantity": 3, "unit": "pcs", "items_per_unit": 1, "virtual_name": "Bracket"}

    saved = await clerk.put(
        url,
        json={**body, "expected_edit_version": await line_version(clerk, order_id, line_id)},
    )
    assert saved.status_code == 200, saved.text
    assert saved.json()["price"] is None
    refused = await clerk.put(
        url,
        json={
            **body,
            "price": 1,
            "expected_edit_version": await line_version(clerk, order_id, line_id),
        },
    )
    assert refused.status_code == 403

    [line] = (await buyer.get(f"{ORDERS}/{order_id}")).json()["items"]
    assert (line["quantity"], line["price"]) == (3, PRICE)

    # Who may write costs still clears a price by leaving it out.
    cleared = await buyer.put(
        url,
        json={**body, "expected_edit_version": await line_version(buyer, order_id, line_id)},
    )
    assert cleared.json()["price"] is None


async def test_reading_alone_does_not_let_a_price_be_changed(
    auth_client: Any, buyer: httpx.AsyncClient, ids: tuple[int, int], priced: Any
) -> None:
    order_id, _ = priced
    reader = await auth_client(
        username="reader",
        email="reader@example.com",
        permissions=[*ORDERING, Permission.READ_COSTS],
    )
    seen = await reader.get(f"{ORDERS}/{order_id}")
    assert seen.json()["items"][0]["price"] == PRICE

    added = await reader.post(f"{ORDERS}/{order_id}/items", json=_line(ids, order_id, price=1))
    costs = await reader.put(
        f"{ORDERS}/{order_id}/extra-costs",
        json={"costs": [], "expected_edit_version": await order_version(reader, order_id)},
    )

    assert (added.status_code, costs.status_code) == (403, 403)
    unpriced = await reader.post(f"{ORDERS}/{order_id}/items", json=_line(ids, order_id))
    assert unpriced.status_code == 201, unpriced.text


async def test_offers_are_hidden_and_neither_recorded_nor_awarded(
    buyer: httpx.AsyncClient, clerk: httpx.AsyncClient, ids: tuple[int, int]
) -> None:
    supplier_id, project_id = ids
    created = await clerk.post(
        f"{RFQ}/",
        json={
            "supplier_ids": [supplier_id],
            "lines": [
                {
                    "virtual_name": "Bracket",
                    "project_id": project_id,
                    "quantity": 1,
                    "unit": "pcs",
                    "demands": [],
                }
            ],
        },
    )
    assert created.status_code == 201, created.text
    request = created.json()
    row_id, line_id = request["suppliers"][0]["id"], request["lines"][0]["id"]
    offer_url = f"{RFQ}/{request['id']}/suppliers/{row_id}/offer"
    offer = {"quotes": [{"line_id": line_id, "unit_price": OFFERED, "lead_time_days": 5}]}

    assert (await clerk.put(offer_url, json=offer)).status_code == 403
    recorded = await buyer.put(offer_url, json=offer)
    assert recorded.status_code == 200, recorded.text
    assert str(OFFERED) in recorded.text

    for path in (f"{RFQ}/", f"{RFQ}/{request['id']}"):
        assert str(OFFERED) not in (await clerk.get(path)).text
    hidden = (await clerk.get(f"{RFQ}/{request['id']}")).json()
    assert hidden["costs_hidden"] is True
    assert hidden["suppliers"][0]["quotes"][0]["lead_time_days"] == 5
    assert hidden["lines"][0]["cheapest_supplier_id"] is None

    award = await clerk.post(
        f"{RFQ}/{request['id']}/award",
        json={
            "awards": [{"line_id": line_id, "supplier_row_id": row_id}],
            "expected_edit_version": hidden["edit_version"],
        },
    )
    assert award.status_code == 403
    files = await clerk.get(f"{API_WEB}/quote-request-suppliers/{row_id}/files")
    assert files.json() == []
