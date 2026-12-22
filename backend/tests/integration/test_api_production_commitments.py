"""
The commitment over HTTP on SQLite: the overview per resource, extending
the commitment with and without re-dating, uncommitting an order, the
planning permission all three writes need, and the purge keeping a plan an
order is still committed to.
"""

from dataclasses import replace
from datetime import timedelta

import pytest
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.fulfillment.adapters.inbound.api.deps.production import build_purge_expired_plans
from src.modules.fulfillment.adapters.outbound.persistence.models.production_order_model import (
    ProductionOrderOrmModel,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories.production_order_repository import (
    SqlAlchemyProductionOrderRepository,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories.production_plan_repository import (
    SqlAlchemyProductionPlanRepository,
)
from src.modules.fulfillment.application.use_cases.production_commitment import extend_commitment
from src.modules.fulfillment.application.use_cases.production_commitment import (
    uncommit_production_order,
)
from src.modules.fulfillment.domain.entities.production_plan import ProductionPlan
from src.modules.fulfillment.domain.entities.production_plan import ProductionPlanEntry
from src.modules.fulfillment.domain.value_objects.plan_kind import PlanKind
from src.modules.fulfillment.domain.value_objects.plan_kind import PlanStatus
from src.shared_kernel.domain.services.clock import now_utc
from tests.integration import _lifecycle_seed as seed
from tests.integration.test_api_auto_plan_stream import _seed_production_settings  # noqa: F401

BASE = "/api/v1/web/production-schedule/commitments"
PLANNER = ["write:production_orders", "write:production_plan"]


@pytest.fixture(autouse=True)
def _no_walk(monkeypatch) -> None:
    """The walk after a commitment write is not under test here; it would
    leave the orders on the unseeded machine undated."""

    async def skip(recompute, *, after: str) -> None:
        return None

    for module in (extend_commitment, uncommit_production_order):
        monkeypatch.setattr(module, "recompute_schedule_after_commit", skip)


async def _seed(db: AsyncSession) -> tuple[int, int]:
    """One order on machine 1 starting within the hour, inside any horizon,
    and one two months out, beyond it."""
    lot = await seed.lot(db, "in_progress")
    position = await seed.position(db, lot, "internal", "pending")
    soon = now_utc() + timedelta(hours=1)
    far = now_utc() + timedelta(days=60)
    inside = await seed.production_order(
        db,
        position,
        "queued",
        machine_id=1,
        queue_sequence=1,
        planned_start=soon,
        planned_end=soon + timedelta(hours=1),
    )
    beyond = await seed.production_order(
        db,
        position,
        "queued",
        machine_id=1,
        queue_sequence=2,
        planned_start=far,
        planned_end=far + timedelta(hours=1),
    )
    await seed.settle(db)
    return inside.id, beyond.id


async def _order(db: AsyncSession, order_id: int):
    db.expire_all()
    order = await SqlAlchemyProductionOrderRepository(db).get_by_id(order_id)
    assert order is not None
    return order


async def test_extending_commits_the_horizon_and_the_overview_follows(
    db: AsyncSession, auth_client
) -> None:
    inside_id, beyond_id = await _seed(db)
    client = await auth_client(permissions=PLANNER)

    before = (await client.get(BASE)).json()
    # Floor views read the tolerance and the stale age here, since they cannot
    # read the settings.
    assert before["dispatch_tolerance"] == 3
    assert before["stale_after_working_days"] == 2
    [machine] = before["resources"]
    assert (machine["machine_id"], machine["stale"], machine["new_orders"]) == (1, True, 1)
    assert machine["committed_through"] is None

    extended = await client.post(f"{BASE}/extend", json={})

    assert extended.status_code == 200
    assert extended.json()["committed"] == 1
    inside, beyond = await _order(db, inside_id), await _order(db, beyond_id)
    assert inside.committed_plan_id is not None and inside.committed_day is not None
    assert beyond.committed_plan_id is None
    plan = await SqlAlchemyProductionPlanRepository(db).get_latest(PlanKind.COMMITTED)
    assert plan is not None and plan.id == inside.committed_plan_id
    [machine] = (await client.get(BASE)).json()["resources"]
    assert (machine["stale"], machine["new_orders"]) == (False, 0)
    assert machine["committed_through"] == inside.committed_day.isoformat()

    detail = (await client.get(f"/api/v1/web/production-orders/{inside_id}")).json()
    assert (detail["committed"], detail["committed_day"]) == (
        True,
        inside.committed_day.isoformat(),
    )


async def test_re_dating_moves_the_committed_day_to_the_forecast(
    db: AsyncSession, auth_client
) -> None:
    inside_id, _beyond_id = await _seed(db)
    client = await auth_client(permissions=PLANNER)
    await client.post(f"{BASE}/extend", json={})
    forecast_day = (await _order(db, inside_id)).committed_day
    assert forecast_day is not None
    slipped = forecast_day - timedelta(days=3)
    await db.execute(
        update(ProductionOrderOrmModel)
        .where(ProductionOrderOrmModel.id == inside_id)
        .values(committed_day=slipped)
    )
    await db.commit()

    [shift] = (await client.get(BASE)).json()["shifted"]
    assert (shift["order_id"], shift["committed_day"]) == (inside_id, slipped.isoformat())
    kept = await client.post(f"{BASE}/extend", json={})
    assert kept.json()["redated"] == 0
    assert (await _order(db, inside_id)).committed_day == slipped

    redated = await client.post(f"{BASE}/extend", json={"redate": True})

    assert redated.json()["redated"] == 1
    assert (await _order(db, inside_id)).committed_day == forecast_day


async def test_uncommitting_makes_the_order_provisional(db: AsyncSession, auth_client) -> None:
    inside_id, _beyond_id = await _seed(db)
    client = await auth_client(permissions=PLANNER)
    await client.post(f"{BASE}/extend", json={})

    resp = await client.delete(f"/api/v1/web/production-orders/{inside_id}/commitment")

    assert resp.status_code == 200
    assert (resp.json()["committed"], resp.json()["committed_day"]) == (False, None)
    order = await _order(db, inside_id)
    assert (order.committed_plan_id, order.committed_day) == (None, None)


async def test_the_commitment_writes_need_the_planning_permission(
    db: AsyncSession, auth_client
) -> None:
    inside_id, _beyond_id = await _seed(db)
    floor = await auth_client(permissions=["write:production_orders"])

    assert (await floor.get(BASE)).status_code == 200
    assert (await floor.post(f"{BASE}/extend", json={})).status_code == 403
    uncommit = await floor.delete(f"/api/v1/web/production-orders/{inside_id}/commitment")
    assert uncommit.status_code == 403
    assert (await _order(db, inside_id)).committed_plan_id is None


async def test_a_commitment_is_not_written_to_an_order_that_turned_terminal(
    db: AsyncSession, allow_lifecycle_drift
) -> None:
    # Read while queued, completed by someone else before the write; the
    # status is stored bare, since only the write under test matters.
    inside_id, _beyond_id = await _seed(db)
    order = await _order(db, inside_id)
    await db.execute(
        update(ProductionOrderOrmModel)
        .where(ProductionOrderOrmModel.id == inside_id)
        .values(status="completed")
    )
    await db.commit()

    order.committed_plan_id, order.committed_day = 1, now_utc().date()
    await SqlAlchemyProductionOrderRepository(db).save_commitments([order])
    await db.commit()

    assert (await _order(db, inside_id)).committed_plan_id is None


async def test_an_amendment_does_not_count_as_a_resources_newest_commit(
    db: AsyncSession,
) -> None:
    inside_id, _beyond_id = await _seed(db)
    order = await _order(db, inside_id)
    repo = SqlAlchemyProductionPlanRepository(db)
    entry = ProductionPlanEntry(
        id=0,
        production_order_id=order.id,
        lot_position_id=order.lot_position_id,
        lot_id=order.lot_id,
        position_sequence=1,
        production_order_number=order.production_order_number,
        machine_id=1,
        machine_pool_id=None,
        queue_sequence=1,
        planned_start=order.planned_start,
        planned_end=order.planned_end,
        duration_minutes=60,
    )
    plan = ProductionPlan(
        id=0,
        kind=PlanKind.AMENDMENT,
        engine="constructive",
        engine_version="3",
        plan_day=now_utc().date(),
        created=now_utc(),
        status=PlanStatus.RECORDED,
        entries=[entry],
    )
    await repo.add(plan)
    await db.commit()

    assert await repo.last_commits() == {}
    await repo.add(replace(plan, kind=PlanKind.COMMITTED))
    await db.commit()
    assert set(await repo.last_commits()) == {(1, None)}


async def test_the_purge_keeps_a_plan_an_order_is_committed_to(
    db: AsyncSession, auth_client
) -> None:
    # The second extension records the order again, so only the first plan
    # is left without an order committed to it.
    inside_id, _beyond_id = await _seed(db)
    client = await auth_client(permissions=PLANNER)
    await client.post(f"{BASE}/extend", json={})
    await client.post(f"{BASE}/extend", json={})
    plan_id = (await _order(db, inside_id)).committed_plan_id

    deleted = await build_purge_expired_plans(db).execute(now=now_utc() + timedelta(days=1000))
    await db.commit()

    assert deleted == 1
    kept = await SqlAlchemyProductionPlanRepository(db).get_latest(PlanKind.COMMITTED)
    assert kept is not None and kept.id == plan_id
