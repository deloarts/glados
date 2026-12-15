"""
HTTP-level coverage of Auto-Plan's review: the stream ending in a draft
that writes nothing, and the confirm and discard routes with their
permissions.
The draft store and the run registry are in-memory fakes, so nothing here
needs a Redis server.
"""

import json

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.fulfillment.adapters.inbound.api.deps import production as production_deps
from src.modules.fulfillment.adapters.inbound.api.v1.web.endpoints import (
    production_schedule as stream_module,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories.production_order_repository import (
    SqlAlchemyProductionOrderRepository,
)
from src.modules.fulfillment.infrastructure import autoplan_run_registry as registry
from tests.integration.test_api_auto_plan_stream import FakeRedis
from tests.integration.test_api_auto_plan_stream import _parse_sse_frames
from tests.integration.test_api_auto_plan_stream import _seed_order_on_machine
from tests.integration.test_api_auto_plan_stream import _seed_production_settings  # noqa: F401
from tests.unit.auto_plan.fakes import MemoryDraftStore

BASE = "/api/v1/web/production-schedule"
STREAM = f"{BASE}/auto-plan/stream"
PLANNER = ["write:production_orders", "write:production_plan"]


@pytest.fixture
def drafts(monkeypatch) -> MemoryDraftStore:
    store = MemoryDraftStore()
    monkeypatch.setattr(production_deps, "build_auto_plan_draft_store", lambda: store)
    fake = FakeRedis()
    monkeypatch.setattr(registry, "get_async_redis_client", lambda: fake)
    monkeypatch.setattr(stream_module, "get_async_redis_client", lambda: fake)
    return store


async def _draft(client) -> dict:
    resp = await client.post(STREAM, json={})
    assert resp.status_code == 200
    [result] = [
        json.loads(data) for event, data in _parse_sse_frames(resp.text) if event == "result"
    ]
    assert result["draft"] is not None
    return result


async def test_a_draft_is_written_only_once_a_planner_confirms_it(
    db: AsyncSession, auth_client, create_user, drafts: MemoryDraftStore
) -> None:
    owner = await create_user(username="draft-owner", email="draft-owner@example.com")
    order, _machine = await _seed_order_on_machine(db, owner.id)
    client = await auth_client(permissions=["write:production_orders"])

    result = await _draft(client)
    assert [p["order_id"] for p in result["proposals"]] == [order.id]
    assert result["proposals"][0]["after_planned_start"] is not None
    stored = await SqlAlchemyProductionOrderRepository(db).get_by_id(order.id)
    assert stored is not None and stored.planned_start is None

    confirm = f"{BASE}/auto-plan/drafts/{result['draft']['id']}/confirm"
    refused = await client.post(confirm)
    assert refused.status_code == 403

    client = await auth_client(permissions=PLANNER, username="planner", email="planner@example.com")
    result = await _draft(client)
    confirmed = await client.post(f"{BASE}/auto-plan/drafts/{result['draft']['id']}/confirm")

    assert confirmed.status_code == 200
    assert confirmed.json() == {"written": 1}
    db.expire_all()
    stored = await SqlAlchemyProductionOrderRepository(db).get_by_id(order.id)
    assert stored is not None and stored.planned_start is not None


async def test_a_discarded_draft_cannot_be_confirmed(
    db: AsyncSession, auth_client, create_user, drafts: MemoryDraftStore
) -> None:
    owner = await create_user(username="draft-owner", email="draft-owner@example.com")
    await _seed_order_on_machine(db, owner.id)
    client = await auth_client(permissions=PLANNER)
    draft_id = (await _draft(client))["draft"]["id"]

    discarded = await client.delete(f"{BASE}/auto-plan/drafts/{draft_id}")
    confirmed = await client.post(f"{BASE}/auto-plan/drafts/{draft_id}/confirm")

    assert discarded.status_code == 204
    assert confirmed.status_code == 404
    assert confirmed.json()["code"] == "AutoPlanDraftNotFoundError"
