"""
What production cost over HTTP beyond one lot: a production order with its
real cost, or the expected one at today's rates while it is open, the
in-house cost of a project, and the cost per machine and month.
"""

from datetime import UTC
from datetime import date
from datetime import datetime
from datetime import timedelta
from typing import Any

import pytest
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.fulfillment.adapters.outbound.persistence.models.production_order_model import (
    ProductionOrderOrmModel,
)
from src.modules.platform.domain.value_objects.permission import Permission
from tests.integration.repository_reads._graph import Graph
from tests.integration.test_api_learned_estimates import END
from tests.integration.test_api_learned_estimates import _completed
from tests.integration.test_api_learned_estimates import _method
from tests.integration.test_production_order_costs import PERMISSIONS
from tests.integration.test_production_order_costs import RATES
from tests.integration.test_production_order_costs import _labour
from tests.integration.test_production_order_costs import _pass
from tests.integration.test_production_order_costs import machine_id as machine_id

URL = "/api/v1/web/production-costs"
DAY = END.date()

pytestmark = pytest.mark.usefixtures("allow_lifecycle_drift")


@pytest.fixture
async def client(auth_client: Any) -> Any:
    return await auth_client(permissions=PERMISSIONS)


async def _machine_rate(client: Any, machine_id: int, valid_from: date, amount: int) -> None:
    body = {
        "kind": "machine",
        "machine_id": machine_id,
        "valid_from": valid_from.isoformat(),
        "amount": amount,
    }
    created = await client.post(f"{RATES}/", json=body)
    assert created.status_code == 201, created.text


async def _set(db: AsyncSession, order_id: int, **values: object) -> None:
    await db.execute(
        update(ProductionOrderOrmModel)
        .where(ProductionOrderOrmModel.id == order_id)
        .values(**values)
    )
    await db.commit()


async def _order_cost(client: Any, order_id: int) -> dict[str, Any]:
    answer = await client.get(f"{URL}/production-orders/{order_id}")
    assert answer.status_code == 200, answer.text
    return answer.json()


async def test_a_completed_order_shows_its_cost_with_the_rates_it_was_made_at(
    client: Any, db: AsyncSession, machine_id: int
) -> None:
    _lot, _position, order_id = await _completed(db, await _method(client))
    await _set(db, order_id, machine_id=machine_id)
    await _pass(db)
    assert (await _order_cost(client, order_id))["gaps"] == ["machine_rate", "labour_rate"]

    await _labour(client, DAY, 5000)
    assert (await _order_cost(client, order_id))["gaps"] == ["machine_rate"]
    await _machine_rate(client, machine_id, DAY - timedelta(days=3), 4200)
    waiting = await _order_cost(client, order_id)
    assert (waiting["cost"], waiting["gaps"]) == (None, []), "the job writes it next"

    assert await _pass(db) == 1
    await _labour(client, DAY + timedelta(days=1), 9900)
    found = await _order_cost(client, order_id)
    cost = found["cost"]
    assert found["gaps"] == []
    assert (cost["is_actual"], cost["split_estimated"]) == (True, True)
    assert (cost["machine"], cost["labour"], cost["total"]) == (8400, 10000, 18400)
    assert cost["attended"] == {"minutes": 120.0, "machine": 8400, "labour": 10000}
    assert (cost["machine_hourly"], cost["labour_hourly"]) == (4200, 5000)
    assert cost["machine_rate_from"] == (DAY - timedelta(days=3)).isoformat()
    assert cost["labour_rate_from"] == DAY.isoformat()


async def test_an_open_order_shows_its_expected_cost_at_todays_rates(
    client: Any, db: AsyncSession, machine_id: int
) -> None:
    lot_id, _position, order_id = await _completed(db, await _method(client))
    await _set(db, order_id, status="queued", actual_start=None, actual_end=None)
    await _labour(client, DAY, 5000)
    await _labour(client, datetime.now(UTC).date() - timedelta(days=2), 6000)
    await _labour(client, datetime.now(UTC).date() + timedelta(days=5), 9900)

    found = await _order_cost(client, order_id)
    cost = found["cost"]
    # 10 of the 30 planned minutes are setup, and manual work has no machine.
    assert (cost["is_actual"], cost["machine_hourly"]) == (False, None)
    assert (cost["setup"]["labour"], cost["attended"]["labour"]) == (1000, 2000)
    lot = (await client.get(f"{URL}/lots/{lot_id}")).json()
    assert lot["total"] == 0, "what is expected is not in the cost so far"
    assert lot["open"] == {
        "orders": 1,
        "machine": 0,
        "labour": 3000,
        "total": 3000,
        "unknown_orders": 0,
    }

    await _set(db, order_id, machine_id=machine_id)
    assert (await _order_cost(client, order_id))["gaps"] == ["machine_rate"]
    lot = (await client.get(f"{URL}/lots/{lot_id}")).json()
    assert (lot["open"]["total"], lot["open"]["unknown_orders"]) == (0, 1)

    await _set(db, order_id, machine_id=None, estimated_duration_minutes=0)
    assert (await _order_cost(client, order_id))["gaps"] == ["time"]
    await _set(db, order_id, status="canceled")
    assert await _order_cost(client, order_id) == {
        "production_order_id": order_id,
        "cost": None,
        "gaps": [],
    }


async def test_a_project_and_a_machine_sum_their_completed_orders(
    client: Any, db: AsyncSession, machine_id: int, create_user: Any
) -> None:
    user = await create_user(username="seeder", email="seeder@example.com")
    project_id = (await Graph(db, user, user).project()).id
    method = await _method(client)
    on_machine, _manual, later, unbooked = [
        (await _completed(db, method, project_id))[2] for _ in range(4)
    ]
    await _set(db, on_machine, machine_id=machine_id)
    april = END + timedelta(days=30)
    await _set(
        db,
        later,
        machine_id=machine_id,
        actual_start=april - timedelta(hours=1),
        actual_end=april,
    )
    await _set(db, unbooked, actual_start=END, actual_end=END)
    await _labour(client, DAY, 5000)
    await _machine_rate(client, machine_id, DAY, 4200)
    await _pass(db)

    project = (await client.get(f"{URL}/projects/{project_id}")).json()
    assert project["completed_orders"] == 4
    assert project["uncosted_orders"] == 1, "nobody knows the time of the unbooked one"
    assert project["total"] == project["machine"] + project["labour"] > 0

    async def _machines(**params: object) -> dict[str, Any]:
        query = {"date_from": "2026-03-01", "date_to": "2026-04-30", **params}
        answer = await client.get(f"{URL}/machines", params=query)
        assert answer.status_code == 200, answer.text
        return answer.json()

    report = await _machines()
    assert report["months"] == ["2026-03-01", "2026-04-01"]
    rows = {r["machine_name"]: r for r in report["rows"]}
    assert set(rows) == {"COST-MILL", None}
    assert sum(r["total"] for r in report["rows"]) == project["total"]
    assert report["uncosted_orders"] == project["uncosted_orders"]
    assert (rows[None]["machine"], rows[None]["labour"]) == (0, 10000)
    months = [(m["month"], m["machine"], m["labour"]) for m in rows["COST-MILL"]["months"]]
    assert months == [("2026-03-01", 8400, 10000), ("2026-04-01", 4200, 5000)]

    only = await _machines(machine_id=machine_id, project_id=project_id)
    assert [r["machine_name"] for r in only["rows"]] == ["COST-MILL"]
    assert (await _machines(project_id=project_id + 99))["rows"] == []
    assert (await _machines(customer_id=99))["rows"] == []
    assert (await _machines(machine_pool_id=99))["rows"] == []
    one_day = await _machines(date_from="2026-03-01", date_to="2026-03-01")
    assert (one_day["rows"], one_day["uncosted_orders"]) == ([], 0)


@pytest.mark.parametrize(
    "path",
    ["production-orders/1", "projects/1", "machines?date_from=2026-03-01&date_to=2026-03-31"],
)
async def test_every_cost_needs_the_permission(auth_client: Any, path: str) -> None:
    outsider = await auth_client(permissions=[Permission.WRITE_LOTS])
    assert (await outsider.get(f"{URL}/{path}")).status_code == 403


async def test_what_does_not_exist_is_not_found_and_a_bad_period_is_refused(client: Any) -> None:
    assert (await client.get(f"{URL}/production-orders/999")).status_code == 404
    assert (await client.get(f"{URL}/projects/999")).status_code == 404
    for first, last in (("2026-03-02", "2026-03-01"), ("2020-01-01", "2026-01-01")):
        answer = await client.get(f"{URL}/machines", params={"date_from": first, "date_to": last})
        assert answer.status_code == 422
