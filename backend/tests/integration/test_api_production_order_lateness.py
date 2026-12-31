"""
The two kinds of late over HTTP, in a tenant in Vienna. The list's filter and
sort run in SQL while the marks on each row come from the domain rules, so the
main test asks both about the same orders.
"""

from datetime import UTC
from datetime import date
from datetime import datetime
from datetime import time
from datetime import timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import insert
from sqlalchemy import select
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from src.bootstrap.adapters.outbound.persistence.repositories.admin_settings_repository import (
    SqlAlchemyAdminSettingsRepository,
)
from src.modules.fulfillment.adapters.outbound.persistence.models.lot_position_model import (
    LotPositionOrmModel,
)
from src.modules.fulfillment.adapters.outbound.persistence.models.production_lot_model import (
    ProductionLotOrmModel,
)
from src.modules.fulfillment.adapters.outbound.persistence.models.production_order_model import (
    ProductionOrderOrmModel,
)
from src.modules.fulfillment.adapters.outbound.persistence.models.production_plan_model import (
    ProductionPlanOrmModel,
)
from src.modules.fulfillment.adapters.outbound.persistence.models.promise_status_model import (
    LotPromiseStatusOrmModel,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories import (
    production_order_repository,
)
from src.modules.fulfillment.domain.value_objects.production_status import ProductionOrderStatus
from src.modules.platform.adapters.outbound.persistence.models.admin_settings_model.general import (
    AdminGeneralSettingsOrmModel,
)
from src.modules.platform.domain.value_objects.permission import Permission
from src.shared_kernel.domain.services.clock import today_in
from tests.integration.repository_reads._graph import NOW
from tests.integration.repository_reads._graph import Graph
from tests.integration.test_api_production_order_list import URL
from tests.integration.test_api_production_order_list import ClientFactory
from tests.integration.test_api_production_order_list import _client
from tests.integration.test_api_production_order_list import _ids
from tests.integration.test_api_production_order_list import _only
from tests.integration.test_api_production_order_list import _Shop

VIENNA = ZoneInfo("Europe/Vienna")
DAY = timedelta(days=1)


def _at(day: date, hour: int, minute: int = 0) -> datetime:
    """A moment of the tenant's day."""
    return datetime.combine(day, time(hour, minute), tzinfo=VIENNA).astimezone(UTC)


class _LateShop(_Shop):
    """The list's shop, with promises on its lots and commitments on its orders."""

    today: date
    plan_id: int

    async def promise(
        self,
        order_id: int,
        status: str,
        target: date | None,
        finish: datetime | None = None,
        *,
        frozen: bool = False,
    ) -> None:
        lot_id = await self.db.scalar(
            select(LotPositionOrmModel.lot_id)
            .join(
                ProductionOrderOrmModel,
                ProductionOrderOrmModel.lot_position_id == LotPositionOrmModel.id,
            )
            .where(ProductionOrderOrmModel.id == order_id)
        )
        await self.db.execute(
            insert(LotPromiseStatusOrmModel).values(
                lot_id=lot_id,
                status=status,
                reason="queue",
                estimated=False,
                assumed=False,
                forecast_finish=finish,
                target_date=target,
                status_since=NOW,
                walk_at=NOW,
                computed_at=NOW,
                frozen_at=NOW if frozen else None,
            )
        )
        await self.db.commit()

    async def commit_to(self, order_id: int, day: date) -> None:
        await self.db.execute(
            update(ProductionOrderOrmModel)
            .where(ProductionOrderOrmModel.id == order_id)
            .values(committed_plan_id=self.plan_id, committed_day=day)
        )
        await self.db.commit()

    async def committed(self, day: date, planned_start: datetime | None = None, **more: Any) -> int:
        order_id = await self.order(planned_start=planned_start, **more)
        await self.commit_to(order_id, day)
        return order_id


@pytest.fixture
async def shop(db: AsyncSession) -> _LateShop:
    shop = _LateShop(await Graph.seed(db))
    await SqlAlchemyAdminSettingsRepository(db).get_general()
    await db.execute(update(AdminGeneralSettingsOrmModel).values(default_timezone="Europe/Vienna"))
    shop.today = today_in(VIENNA)
    plan = ProductionPlanOrmModel(
        created=NOW,
        kind="commit",
        scheduler_mode="current",
        engine="test",
        engine_version="1",
        plan_day=shop.today,
        status="committed",
    )
    db.add(plan)
    await db.commit()
    shop.plan_id = plan.id
    return shop


async def test_late_filters_agree_with_the_marks_row_by_row(
    shop: _LateShop, auth_client: ClientFactory
) -> None:
    today = shop.today
    red = await shop.order()
    await shop.promise(red, "red", today + 9 * DAY)
    running_red = await shop.order(
        ProductionOrderStatus.IN_PROGRESS, actual_start=_at(today - DAY, 8)
    )
    await shop.promise(running_red, "red", today + 9 * DAY)
    passed = await shop.order()
    await shop.promise(passed, "green", today - DAY)
    due_today = await shop.order()
    await shop.promise(due_today, "yellow", today)
    frozen = await shop.order()
    await shop.promise(frozen, "red", today - DAY, frozen=True)
    no_target = await shop.order()
    await shop.promise(no_target, "red", None)
    done = await shop.order(
        ProductionOrderStatus.COMPLETED, actual_start=_at(today - 2 * DAY, 8), quantity=10.0
    )
    await shop.promise(done, "red", today - DAY)
    no_promise = await shop.order()

    # 23:30 of the committed day in Vienna is that day, 00:30 the next one,
    # although both are the same day in UTC.
    ahead = today + 2 * DAY
    on_its_day = await shop.committed(ahead, _at(ahead, 23, 30))
    just_after = await shop.committed(ahead, _at(ahead + DAY, 0, 30))
    undated_ahead = await shop.committed(ahead)
    undated_passed = await shop.committed(today - DAY)
    # Two days on either side of the last change to summer or winter time.
    over_change = await shop.committed(date(2026, 3, 28), _at(date(2026, 3, 29), 12))
    started = await shop.committed(
        today - DAY, status=ProductionOrderStatus.IN_PROGRESS, actual_start=_at(today, 0, 1)
    )
    both = await shop.committed(ahead, _at(ahead + DAY, 8))
    await shop.promise(both, "red", today + DAY)

    every = [red, running_red, passed, due_today, frozen, no_target, done, no_promise, on_its_day]
    every += [just_after, undated_ahead, undated_passed, over_change, started, both]
    client = await _client(auth_client)
    rows = (await client.get(URL, params=[*_only(every), ("limit", 100)])).json()["items"]
    assert len(rows) == len(every)
    delivery = {row["id"] for row in rows if row["delivery_late"]}
    committed = {row["id"] for row in rows if row["committed_day_late"]}

    assert delivery == {red, running_red, passed, both}
    assert committed == {just_after, undated_passed, over_change, both}
    for kinds, expected in (
        (["delivery"], delivery),
        (["committed_day"], committed),
        (["delivery", "committed_day"], delivery | committed),
    ):
        params = [*_only(every), *(("late_kinds", kind) for kind in kinds)]
        assert set(await _ids(client, params)) == expected


@pytest.mark.parametrize("change", [date(2026, 3, 29), date(2026, 10, 25)])
async def test_a_committed_day_with_a_clock_change_ends_at_the_tenants_midnight(
    shop: _LateShop,
    auth_client: ClientFactory,
    monkeypatch: pytest.MonkeyPatch,
    change: date,
) -> None:
    """The day has 23 or 25 hours, and it still lies ahead, so only its own
    end decides."""
    zones: list[str] = []

    def day_before(zone: ZoneInfo) -> date:
        zones.append(zone.key)
        return change - DAY

    monkeypatch.setattr(production_order_repository, "today_in", day_before)
    on_its_day = await shop.committed(change, _at(change, 23, 30))
    just_after = await shop.committed(change, _at(change + DAY, 0, 30))
    every = _only([on_its_day, just_after])
    client = await _client(auth_client)

    rows = (await client.get(URL, params=every)).json()["items"]
    assert {row["id"] for row in rows if row["committed_day_late"]} == {just_after}
    assert await _ids(client, [*every, ("late_kinds", "committed_day")]) == [just_after]
    assert set(zones) == {"Europe/Vienna"}


async def test_late_first_sorts_deliveries_by_target_date_then_committed_days_then_the_rest(
    shop: _LateShop, auth_client: ClientFactory
) -> None:
    today = shop.today
    rest = await shop.order(planned_start=_at(today - 3 * DAY, 8))
    committed = await shop.committed(today - DAY, _at(today, 8))
    late_soon = await shop.order(planned_start=_at(today + 5 * DAY, 8))
    await shop.promise(late_soon, "red", today + DAY)
    late_first = await shop.order()
    await shop.promise(late_first, "red", today - 4 * DAY)
    every = [rest, committed, late_soon, late_first]

    ids = await _ids(await _client(auth_client), [*_only(every), ("order_by", "late")])

    assert ids == [late_first, late_soon, committed, rest]


async def test_an_order_names_its_target_date_and_the_days_it_is_late(
    shop: _LateShop, auth_client: ClientFactory
) -> None:
    today = shop.today
    late = await shop.order()
    await shop.promise(late, "red", today + DAY, _at(today + 4 * DAY, 9))
    held = await shop.order()
    await shop.promise(held, "red", today + 3 * DAY, _at(today + 2 * DAY, 9))
    client = await _client(auth_client)

    row = (await client.get(f"{URL}{late}")).json()
    assert (row["delivery_target_date"], row["delivery_days_late"]) == (
        (today + DAY).isoformat(),
        3,
    )
    # The colour is still held although the forecast is back in time.
    row = (await client.get(f"{URL}{held}")).json()
    assert (row["delivery_late"], row["delivery_days_late"]) == (True, None)


async def test_a_lot_read_carries_the_marks_of_its_orders(
    shop: _LateShop, auth_client: ClientFactory
) -> None:
    order_id = await shop.committed(shop.today - DAY)
    await shop.promise(order_id, "red", shop.today - DAY)
    client = await _client(auth_client)
    lot_id = (await client.get(f"{URL}{order_id}")).json()["lot_id"]

    lot = (await client.get(f"/api/v1/web/production-lots/{lot_id}")).json()

    [order] = lot["positions"][0]["production_orders"]
    assert (order["delivery_late"], order["committed_day_late"]) == (True, True)
    assert order["delivery_days_late"] == 1


async def test_starting_an_order_ends_its_committed_mark_in_the_answer(
    shop: _LateShop, auth_client: ClientFactory
) -> None:
    order_id = await shop.committed(shop.today - DAY, _at(shop.today, 8), alteration=True)
    # The start plans the lot anew, so the promise needs a real date to miss.
    await shop.db.execute(
        update(ProductionLotOrmModel).values(required_delivery_date=shop.today - DAY)
    )
    await shop.promise(order_id, "red", shop.today - DAY)
    client = await auth_client(
        permissions=[Permission.WRITE_PRODUCTION_ORDERS],
        username="operator",
        email="operator@example.com",
    )
    assert (await client.get(f"{URL}{order_id}")).json()["committed_day_late"] is True

    response = await client.post(f"{URL}{order_id}/start", json={})

    assert response.status_code == 200, response.text
    body = response.json()
    assert (body["committed_day_late"], body["delivery_late"]) == (False, True)


async def test_a_new_commitment_ends_the_committed_mark(
    shop: _LateShop, auth_client: ClientFactory
) -> None:
    order_id = await shop.committed(shop.today - DAY, _at(shop.today, 23, 59))
    client = await auth_client(
        permissions=[Permission.WRITE_PRODUCTION_PLAN],
        username="planner",
        email="planner@example.com",
    )
    assert (await client.get(f"{URL}{order_id}")).json()["committed_day_late"] is True

    response = await client.post(
        "/api/v1/web/production-schedule/commitments/extend", json={"redate": True}
    )

    assert response.status_code == 200, response.text
    order = (await client.get(f"{URL}{order_id}")).json()
    assert order["committed_day"] >= shop.today.isoformat()
    assert order["committed_day_late"] is False
