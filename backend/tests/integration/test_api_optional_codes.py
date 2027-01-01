"""
An empty GTIN, VAT ID or Data Portal code means none. The live-row indexes
exempt only NULL, so a stored blank would refuse the second item or company
without a code. Also covers what a supplier may refer to and what a customer's
change log keeps.
"""

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.catalogue.adapters.outbound.persistence.models.customer_model import (
    CustomerOrmModel,
)
from src.modules.platform.domain.value_objects.permission import Permission
from tests.integration._edit_versions import row_version

SUPPLIERS = "/api/v1/web/suppliers"
CUSTOMERS = "/api/v1/web/customers"
ITEMS = "/api/v1/web/bought-items"


@pytest.fixture
async def client(auth_client) -> httpx.AsyncClient:
    return await auth_client(permissions=Permission.ALL)


async def _create(client: httpx.AsyncClient, base: str, **body: object) -> dict:
    response = await client.post(f"{base}/", json=body)
    assert response.status_code == 201, response.text
    return response.json()


@pytest.mark.parametrize("blank", ["", "  "])
@pytest.mark.parametrize("base", [SUPPLIERS, CUSTOMERS])
async def test_two_companies_with_a_blank_vat_id_both_save(client, base, blank) -> None:
    first = await _create(client, base, name="One", vat_id=blank)
    second = await _create(client, base, name="Two", vat_id=blank)
    assert first["vat_id"] is None
    assert second["vat_id"] is None


async def test_a_vat_id_is_stored_without_surrounding_blanks(client) -> None:
    created = await _create(client, SUPPLIERS, name="One", vat_id=" ATU1 ")
    assert created["vat_id"] == "ATU1"


async def test_two_items_with_a_blank_gtin_both_save_and_an_update_clears_it(client) -> None:
    maker = await _create(client, SUPPLIERS, name="Maker")
    body = {"article_name": "Bolt", "manufacturer_id": maker["id"]}
    first = await _create(client, ITEMS, order_code_1="A", gtin="", **body)
    second = await _create(client, ITEMS, order_code_1="B", gtin="4012345678901", **body)
    assert first["gtin"] is None

    url = f"{ITEMS}/{second['id']}"
    response = await client.put(
        url,
        json={
            **body,
            "order_code_1": "B",
            "status": "active",
            "gtin": " ",
            "expected_edit_version": await row_version(client, url),
        },
    )
    assert response.status_code == 200, response.text
    assert response.json()["gtin"] is None


@pytest.mark.parametrize("field", ["capability_ids", "article_group_ids"])
async def test_a_supplier_with_an_unknown_group_is_refused(client, field) -> None:
    """The repository links only the rows it finds, so the id used to vanish."""
    response = await client.post(f"{SUPPLIERS}/", json={"name": "One", field: [987654]})
    assert response.status_code == 404
    assert "987654" in response.text

    created = await _create(client, SUPPLIERS, name="One")
    url = f"{SUPPLIERS}/{created['id']}"
    response = await client.put(
        url,
        json={
            "name": "One",
            "level": "B",
            field: [987654],
            "expected_edit_version": await row_version(client, url),
        },
    )
    assert response.status_code == 404


async def test_restoring_a_supplier_whose_portal_code_is_taken_is_a_conflict(client) -> None:
    first = await _create(client, SUPPLIERS, name="One", edp_code="SIE")
    assert (await client.post(f"{SUPPLIERS}/{first['id']}/archive")).status_code == 200
    await _create(client, SUPPLIERS, name="Two", edp_code="SIE")

    response = await client.post(f"{SUPPLIERS}/{first['id']}/restore")
    assert response.status_code == 409
    assert "SIE" in response.text


async def test_a_customer_keeps_a_change_log(client, db: AsyncSession) -> None:
    created = await _create(client, CUSTOMERS, name="Old name")
    url = f"{CUSTOMERS}/{created['id']}"
    response = await client.put(
        url,
        json={
            "name": "New name",
            "level": "B",
            "expected_edit_version": await row_version(client, url),
        },
    )
    assert response.status_code == 200, response.text
    assert (await client.post(f"{url}/archive")).status_code == 200
    assert (await client.post(f"{url}/restore")).status_code == 200

    changes = await db.scalar(
        select(CustomerOrmModel.changes).where(CustomerOrmModel.id == created["id"])
    )
    assert changes is not None
    log = "\n".join(str(entry) for entry in changes)
    for part in ("Customer created.", "New name", "Customer archived.", "Customer restored."):
        assert part in log
