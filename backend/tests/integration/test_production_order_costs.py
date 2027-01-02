"""
The cost pass over the real repositories on SQLite: it costs a completed
order with the rates of its completion day, waits while a rate is missing,
freezes the cost against later rates, and replaces it when the actual time
changes. A rate that finished work was costed with can no longer be changed.
"""

from datetime import UTC
from datetime import date
from datetime import datetime
from datetime import timedelta

import pytest
from sqlalchemy import select
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.fulfillment.adapters.inbound.api.deps.cost_rates import (
    build_sync_production_order_costs,
)
from src.modules.fulfillment.adapters.inbound.api.deps.learning import (
    build_sync_learned_estimate_samples,
)
from src.modules.fulfillment.adapters.outbound.persistence.models.production_order_cost_model import (
    ProductionOrderCostOrmModel,
)
from src.modules.fulfillment.adapters.outbound.persistence.models.production_order_model import (
    ProductionOrderOrmModel,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories.production_machine_repository import (
    SqlAlchemyProductionMachineRepository,
)
from src.modules.fulfillment.domain.entities.production_machine import ProductionMachine
from src.modules.platform.domain.value_objects.permission import Permission
from tests.integration.test_api_learned_estimates import END
from tests.integration.test_api_learned_estimates import _assess
from tests.integration.test_api_learned_estimates import _completed
from tests.integration.test_api_learned_estimates import _method

RATES = "/api/v1/web/cost-rates"
PERMISSIONS = [Permission.WRITE_FABRICATION_METHODS, Permission.READ_COSTS, Permission.WRITE_COSTS]

pytestmark = pytest.mark.usefixtures("allow_lifecycle_drift")


@pytest.fixture
async def machine_id(db: AsyncSession, create_user) -> int:
    creator = await create_user(username="machinist", email="machinist@example.com")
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
            creator_id=creator.id,
        )
    )
    await db.commit()
    return saved.id


async def _pass(db: AsyncSession) -> int:
    await build_sync_learned_estimate_samples(db).execute()
    return await build_sync_production_order_costs(db).execute()


async def _costs(db: AsyncSession, order_id: int) -> list[ProductionOrderCostOrmModel]:
    rows = await db.scalars(
        select(ProductionOrderCostOrmModel)
        .where(ProductionOrderCostOrmModel.production_order_id == order_id)
        .order_by(ProductionOrderCostOrmModel.id)
        .execution_options(populate_existing=True)
    )
    return list(rows)


async def _labour(client, valid_from: date, amount: int) -> dict:
    body = {
        "kind": "production_labour",
        "valid_from": valid_from.isoformat(),
        "amount": amount,
    }
    created = await client.post(f"{RATES}/", json=body)
    assert created.status_code == 201, created.text
    return created.json()


async def test_an_order_waits_for_a_rate_and_keeps_its_cost_afterwards(
    auth_client, db: AsyncSession
) -> None:
    client = await auth_client(permissions=PERMISSIONS)
    _lot, _position, order_id = await _completed(db, await _method(client))
    day = END.date()

    assert await _pass(db) == 0
    await _labour(client, day + timedelta(days=1), 9900)
    assert await _pass(db) == 0, "a rate that starts later covers nothing"

    # Entered after the work was done, with an earlier start.
    used = await _labour(client, day - timedelta(days=30), 5000)
    assert await _pass(db) == 1
    [cost] = await _costs(db, order_id)
    assert (cost.labour_rate_id, cost.machine_rate_id) == (used["id"], None)
    # Two booked hours of manual work for one person.
    assert (cost.labour_attended, cost.machine_attended, cost.split_estimated) == (10000, 0, True)

    # A closer rate entered now would win a new lookup.
    await _labour(client, day - timedelta(days=1), 7000)
    assert await _pass(db) == 0
    await _assess(db, order_id, 3.0, datetime.now(UTC))
    assert await _pass(db) == 1
    old, new = await _costs(db, order_id)
    assert old.superseded_at is not None
    assert new.superseded_at is None
    assert (new.labour_rate_id, new.labour_hourly) == (used["id"], 5000)
    # 10 minutes of setup and 30 of processing at 50.00 an hour.
    assert (new.labour_setup, new.labour_attended, new.split_estimated) == (833, 2500, False)


async def test_an_order_completed_anew_takes_the_rate_of_its_new_day(
    auth_client, db: AsyncSession
) -> None:
    client = await auth_client(permissions=PERMISSIONS)
    _lot, _position, order_id = await _completed(db, await _method(client))
    await _labour(client, END.date(), 5000)
    later = await _labour(client, END.date() + timedelta(days=7), 6000)
    assert await _pass(db) == 1

    async def _set(**values: object) -> None:
        await db.execute(
            update(ProductionOrderOrmModel)
            .where(ProductionOrderOrmModel.id == order_id)
            .values(**values)
        )
        await db.commit()

    await _set(status="in_progress")
    assert await _pass(db) == 0
    assert all(c.superseded_at is not None for c in await _costs(db, order_id))

    await _set(status="completed", actual_end=END + timedelta(days=10))
    assert await _pass(db) == 1
    assert (await _costs(db, order_id))[-1].labour_rate_id == later["id"]


async def test_an_order_on_a_machine_also_waits_for_the_machine_rate(
    auth_client, db: AsyncSession, machine_id: int
) -> None:
    client = await auth_client(permissions=PERMISSIONS)
    _lot, _position, order_id = await _completed(db, await _method(client))
    await db.execute(
        update(ProductionOrderOrmModel)
        .where(ProductionOrderOrmModel.id == order_id)
        .values(machine_id=machine_id)
    )
    await db.commit()
    await _assess(db, order_id, 3.0, datetime.now(UTC))
    await _labour(client, END.date(), 6000)
    assert await _pass(db) == 0

    body = {
        "kind": "machine",
        "machine_id": machine_id,
        "valid_from": END.date().isoformat(),
        "amount": 4200,
    }
    assert (await client.post(f"{RATES}/", json=body)).status_code == 201
    assert await _pass(db) == 1
    [cost] = await _costs(db, order_id)
    # 10 minutes of setup and 30 of processing, machine at 42.00, person at 60.00.
    assert (cost.machine_setup, cost.machine_attended) == (700, 2100)
    assert (cost.labour_setup, cost.labour_attended) == (1000, 3000)


async def test_a_rate_finished_work_was_costed_with_keeps_its_amount_and_start(
    auth_client, db: AsyncSession
) -> None:
    client = await auth_client(permissions=PERMISSIONS)
    await _completed(db, await _method(client))
    rate = await _labour(client, END.date(), 5000)
    unused = await _labour(client, END.date() + timedelta(days=1), 5100)
    assert rate["in_use"] is False
    assert await _pass(db) == 1

    listed = await client.get(f"{RATES}/", params={"kind": "production_labour"})
    assert {r["id"]: r["in_use"] for r in listed.json()} == {rate["id"]: True, unused["id"]: False}
    url, same = f"{RATES}/{rate['id']}", {"valid_from": END.date().isoformat(), "amount": 5000}
    refused = await client.put(url, json={**same, "amount": 5050})
    assert (refused.status_code, refused.json()["code"]) == (409, "CostRateInUseError")
    assert (await client.delete(url)).status_code == 409

    noted = await client.put(url, json={**same, "note": "Collective agreement 2026"})
    assert (noted.status_code, noted.json()["in_use"]) == (200, True)
    assert (await client.delete(f"{RATES}/{unused['id']}")).status_code == 204
