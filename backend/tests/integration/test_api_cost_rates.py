"""
HTTP round trip of the hourly cost rates: who may read and change them, the
history of a machine and of labour, which rate holds today, and what an
attended hour costs with the machine's tending load.
"""

from datetime import UTC
from datetime import datetime
from datetime import timedelta

import pytest
from sqlalchemy.orm import Session

from src.modules.fulfillment.adapters.outbound.persistence.repositories.production_machine_repository import (
    SqlAlchemyProductionMachineRepository,
)
from src.modules.fulfillment.domain.entities.production_machine import ProductionMachine
from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.value_objects.permission import Permission
from tests.integration.conftest import auth_headers

BASE = "/api/v1/web/cost-rates"


@pytest.fixture
async def accountant(create_user) -> User:
    return await create_user(
        username="accountant",
        email="accountant@example.com",
        permissions=[Permission.READ_COSTS, Permission.WRITE_COST_RATES, Permission.WRITE_MACHINES],
    )


@pytest.fixture
async def machine(db: Session, accountant: User) -> ProductionMachine:
    saved = await SqlAlchemyProductionMachineRepository(db).save(
        ProductionMachine(
            id=0,
            created=datetime.now(UTC),
            changed=None,
            changes=[],
            archived=False,
            internal_name="COST-MILL",
            vendor="Contoso",
            model="VF-2",
            fabrication_method_ids=[],
            max_part_dimension=None,
            note=None,
            creator_id=accountant.id,
        )
    )
    await db.commit()
    return saved


def _labour(valid_from: str, amount: int, kind: str = "production_labour") -> dict[str, object]:
    return {"kind": kind, "valid_from": valid_from, "amount": amount}


def _machine(machine_id: int, valid_from: str, amount: int) -> dict[str, object]:
    return {
        "kind": "machine",
        "machine_id": machine_id,
        "valid_from": valid_from,
        "amount": amount,
    }


async def test_current_takes_the_latest_started_rate_and_the_tending_load(
    client, accountant: User, machine: ProductionMachine
) -> None:
    headers = await auth_headers(accountant)
    future = (datetime.now(UTC) + timedelta(days=30)).date().isoformat()
    for body in (
        _machine(machine.id, "2026-01-01", 4200),
        _machine(machine.id, future, 9900),
        # Entered last, started first: a backdated rate does not win.
        _machine(machine.id, "2025-01-01", 3900),
    ):
        created = await client.post(f"{BASE}/", json=body, headers=headers)
        assert created.status_code == 201, created.text

    before = (await client.get(f"{BASE}/current", headers=headers)).json()
    assert before["production_labour"] is None
    assert before["machines"] == [
        {
            "machine_id": machine.id,
            "without_staff": 4200,
            "with_staff": None,
            "valid_from": "2026-01-01",
        }
    ]

    await client.post(f"{BASE}/", json=_labour("2026-01-01", 5000), headers=headers)
    await client.post(
        f"{BASE}/", json=_labour("2026-01-01", 7800, "engineering_labour"), headers=headers
    )
    planned = await client.put(
        f"/api/v1/web/production-machines/{machine.id}/planning",
        json={
            "tending_load": 50,
            "default_unattended_share": 0,
            "plannable_share": 90,
            "unattended_weekly_hours": {str(day): [] for day in range(7)},
        },
        headers=headers,
    )
    assert planned.status_code == 200, planned.text

    after = (await client.get(f"{BASE}/current", headers=headers)).json()
    assert after["machines"][0]["with_staff"] == 4200 + 2500
    assert after["production_labour"] == 5000
    assert after["engineering_labour"] == 7800

    history = await client.get(
        f"{BASE}/", params={"kind": "machine", "machine_id": machine.id}, headers=headers
    )
    assert [r["valid_from"] for r in history.json()] == [future, "2026-01-01", "2025-01-01"]


async def test_one_rate_per_day_and_corrections(client, accountant: User) -> None:
    headers = await auth_headers(accountant)
    first = (
        await client.post(f"{BASE}/", json=_labour("2026-01-01", 5000), headers=headers)
    ).json()
    second = (
        await client.post(f"{BASE}/", json=_labour("2026-07-01", 5200), headers=headers)
    ).json()

    taken = await client.post(f"{BASE}/", json=_labour("2026-01-01", 5100), headers=headers)
    assert (taken.status_code, taken.json()["code"]) == (409, "CostRateDayTakenError")
    moved = await client.put(
        f"{BASE}/{second['id']}",
        json={"valid_from": "2026-01-01", "amount": 5200},
        headers=headers,
    )
    assert moved.status_code == 409
    # The same day is free for the other kind of labour.
    other = await client.post(
        f"{BASE}/", json=_labour("2026-01-01", 7800, "engineering_labour"), headers=headers
    )
    assert other.status_code == 201

    corrected = await client.put(
        f"{BASE}/{first['id']}",
        json={"valid_from": "2026-01-01", "amount": 5050, "note": "Typo"},
        headers=headers,
    )
    assert corrected.status_code == 200
    assert corrected.json()["amount"] == 5050
    assert corrected.json()["changed_by_id"] == accountant.id
    assert len(corrected.json()["changes"]) == 2

    gone = await client.delete(f"{BASE}/{second['id']}", headers=headers)
    assert gone.status_code == 204
    left = await client.get(f"{BASE}/", params={"kind": "production_labour"}, headers=headers)
    assert [r["id"] for r in left.json()] == [first["id"]]


async def test_a_machine_belongs_to_a_machine_rate_only(
    client, accountant: User, machine: ProductionMachine
) -> None:
    headers = await auth_headers(accountant)
    without = {"kind": "machine", "valid_from": "2026-01-01", "amount": 4200}
    with_machine = {**_labour("2026-01-01", 5000), "machine_id": machine.id}
    for body in (without, with_machine):
        refused = await client.post(f"{BASE}/", json=body, headers=headers)
        assert (refused.status_code, refused.json()["code"]) == (422, "InvalidCostRateError")
    unknown = await client.post(f"{BASE}/", json=_machine(9999, "2026-01-01", 1), headers=headers)
    assert unknown.status_code == 404


async def test_costs_need_their_permissions(client, create_user, accountant: User) -> None:
    rate = (
        await client.post(
            f"{BASE}/", json=_labour("2026-01-01", 5000), headers=await auth_headers(accountant)
        )
    ).json()
    outsider = await create_user(
        username="cost-outsider",
        email="cost-outsider@example.com",
        permissions=[Permission.WRITE_MACHINES],
    )
    reader = await create_user(
        username="cost-reader", email="cost-reader@example.com", permissions=[Permission.READ_COSTS]
    )
    blocked = await auth_headers(outsider)
    for path in (f"{BASE}/?kind=production_labour", f"{BASE}/current"):
        assert (await client.get(path, headers=blocked)).status_code == 403
        assert (await client.get(path, headers=await auth_headers(reader))).status_code == 200
    reading = await auth_headers(reader)
    body = _labour("2026-02-01", 5000)
    assert (await client.post(f"{BASE}/", json=body, headers=reading)).status_code == 403
    change = await client.put(f"{BASE}/{rate['id']}", json=body, headers=reading)
    assert change.status_code == 403
    assert (await client.delete(f"{BASE}/{rate['id']}", headers=reading)).status_code == 403
