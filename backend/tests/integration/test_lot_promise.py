"""
The lot and project promises against the real repositories on SQLite: what a
walk's outcome leaves in the promise rows, a lot without orders getting its
promise from a walk that had nothing to walk, the hysteresis before a colour
change stages its event, a completed lot's row frozen, the reads over HTTP
and the morning digest once a day. The default week works Monday to Friday
from 08:00 for eight hours in the tenant's zone. The lots are seeded with
the stored status the promise reads, so the lifecycle drift check is waived
for this module.
"""

from datetime import UTC
from datetime import date
from datetime import datetime
from datetime import timedelta
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import delete
from sqlalchemy import select
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.fulfillment.adapters.inbound.api.deps.production import build_refresh_promises
from src.modules.fulfillment.adapters.inbound.api.deps.production import build_schedule_walk
from src.modules.fulfillment.adapters.inbound.api.deps.production import build_send_promise_digest
from src.modules.fulfillment.adapters.outbound.persistence.models.production_lot_model import (
    ProductionLotOrmModel,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories.production_lot_repository.lot import (
    SqlAlchemyProductionLotRepository,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories.promise_status_repository import (
    SqlAlchemyPromiseStatusRepository,
)
from src.modules.fulfillment.application.services.promise_service import WalkOutcome
from src.modules.fulfillment.domain.entities.production_lot import ProductionLot
from src.modules.fulfillment.domain.entities.promise_status import LotPromiseStatus
from src.modules.fulfillment.domain.services.promise import ScheduledEnd
from src.modules.fulfillment.domain.value_objects.promise_status import PromiseReason
from src.modules.fulfillment.domain.value_objects.promise_status import PromiseStatus
from src.modules.platform.adapters.outbound.persistence.event_outbox import EventOutboxOrmModel
from src.modules.platform.adapters.outbound.persistence.models.notification_model import (
    NotificationOrmModel,
)
from src.modules.platform.const import SERVER_DEFAULT_TIMEZONE
from src.modules.platform.domain.value_objects.permission import Permission
from src.modules.workspace.adapters.outbound.persistence.models.project_model import ProjectOrmModel
from src.shared_kernel.domain.services.clock import as_utc
from tests.integration import _lifecycle_seed as seed
from tests.integration.fakes import FakeReplayGuard

ZONE = ZoneInfo(SERVER_DEFAULT_TIMEZONE)
# Monday 2 March 2026, 09:00 in the tenant's zone.
MONDAY = datetime(2026, 3, 2, 9, 0, tzinfo=ZONE).astimezone(UTC)
FAR = date(2026, 3, 31)

pytestmark = pytest.mark.usefixtures("allow_lifecycle_drift")


async def _project(db: AsyncSession, made: date | None = FAR) -> ProjectOrmModel:
    return await seed.add(
        db,
        ProjectOrmModel(
            project_number="J-PROMISE",
            designated_user_id=1,
            creator_id=1,
            created=MONDAY,
            required_delivery_date_made=made,
        ),
    )


async def _lot_with_order(
    db: AsyncSession, project: ProjectOrmModel, target: date | None = FAR
) -> tuple[int, int]:
    lot = await seed.lot(db, "planned", project_id=project.id, required_delivery_date=target)
    position = await seed.position(db, lot, "internal", "ordered_or_queued")
    order = await seed.production_order(
        db, position, "queued", machine_id=1, queue_sequence=1, estimated_duration_minutes=60
    )
    await seed.settle(db)
    return lot.id, order.id


def _outcome(order_id: int, end: datetime, at: datetime = MONDAY) -> WalkOutcome:
    return WalkOutcome(walk_at=at, scheduled={order_id: ScheduledEnd(end, PromiseReason.QUEUE)})


async def _lot_row(db: AsyncSession, lot_id: int) -> LotPromiseStatus:
    [row] = await SqlAlchemyPromiseStatusRepository(db).get_lot_statuses_by_lot_ids([lot_id])
    return row


async def test_a_walk_outcome_leaves_the_lot_and_project_promise(db: AsyncSession) -> None:
    project = await _project(db)
    lot_id, order_id = await _lot_with_order(db, project)
    end = MONDAY + timedelta(hours=2)

    await build_refresh_promises(db).execute(_outcome(order_id, end))

    row = await _lot_row(db, lot_id)
    assert (row.status, row.reason) == (PromiseStatus.GREEN, PromiseReason.QUEUE)
    assert row.forecast_finish is not None and as_utc(row.forecast_finish) == end
    assert row.target_date == FAR
    [project_row] = await SqlAlchemyPromiseStatusRepository(db).get_all_project_statuses()
    assert (project_row.project_id, project_row.status) == (project.id, PromiseStatus.GREEN)
    assert (project_row.deciding_lot_id, project_row.lot_count) == (lot_id, 1)


async def test_a_walk_without_orders_still_gives_a_lot_its_promise(db: AsyncSession) -> None:
    project = await _project(db)
    # A position without steps has no time estimate at all.
    lot = await seed.lot(db, "planned", project_id=project.id, required_delivery_date=FAR)
    await seed.position(db, lot, "unassigned", "pending")
    # Committed as stored: the reconciler would derive a draft, and the walk
    # path is what this test is about.
    await db.commit()

    await build_schedule_walk(db).walk_covering(None)

    row = await _lot_row(db, lot.id)
    assert (row.status, row.reason) == (PromiseStatus.UNKNOWN, PromiseReason.NO_TIME_ESTIMATE)


async def test_a_colour_change_counts_and_signals_only_after_it_held(db: AsyncSession) -> None:
    project = await _project(db)
    lot_id, order_id = await _lot_with_order(db, project, target=date(2026, 3, 4))
    await build_refresh_promises(db).execute(_outcome(order_id, MONDAY + timedelta(hours=2)))

    late = datetime(2026, 3, 6, 12, 0, tzinfo=ZONE).astimezone(UTC)
    await build_refresh_promises(db).execute(_outcome(order_id, late, MONDAY + timedelta(hours=1)))
    pending = await _lot_row(db, lot_id)
    assert (pending.status, pending.pending_status) == (PromiseStatus.GREEN, PromiseStatus.RED)
    assert not await _events(db, "LotPromiseChanged")

    # The default hysteresis is two hours.
    await build_refresh_promises(db).execute(_outcome(order_id, late, MONDAY + timedelta(hours=3)))
    held = await _lot_row(db, lot_id)
    assert (held.status, held.pending_status) == (PromiseStatus.RED, None)
    assert len(await _events(db, "LotPromiseChanged")) == 1


async def test_an_older_walk_never_overwrites_a_newer_one(db: AsyncSession) -> None:
    project = await _project(db)
    lot_id, order_id = await _lot_with_order(db, project)
    end = MONDAY + timedelta(hours=2)
    await build_refresh_promises(db).execute(_outcome(order_id, end, MONDAY + timedelta(hours=1)))

    await build_refresh_promises(db).execute(_outcome(order_id, end + timedelta(days=1)))

    row = await _lot_row(db, lot_id)
    assert row.forecast_finish is not None and as_utc(row.forecast_finish) == end


async def test_a_completed_lot_keeps_its_promise_frozen(db: AsyncSession) -> None:
    project = await _project(db)
    lot_id, order_id = await _lot_with_order(db, project)
    await build_refresh_promises(db).execute(_outcome(order_id, MONDAY + timedelta(hours=2)))
    await db.execute(
        update(ProductionLotOrmModel)
        .where(ProductionLotOrmModel.id == lot_id)
        .values(status="completed")
    )
    await db.commit()

    await build_refresh_promises(db).execute(
        WalkOutcome(walk_at=MONDAY + timedelta(hours=1), scheduled={})
    )

    row = await _lot_row(db, lot_id)
    assert row.frozen_at is not None
    [project_row] = await SqlAlchemyPromiseStatusRepository(db).get_all_project_statuses()
    assert project_row.frozen_at is not None


async def test_a_canceled_lot_loses_its_promise(db: AsyncSession) -> None:
    project = await _project(db)
    lot_id, order_id = await _lot_with_order(db, project)
    await build_refresh_promises(db).execute(_outcome(order_id, MONDAY + timedelta(hours=2)))
    await db.execute(
        update(ProductionLotOrmModel)
        .where(ProductionLotOrmModel.id == lot_id)
        .values(status="canceled")
    )
    await db.commit()

    await build_refresh_promises(db).execute(
        WalkOutcome(walk_at=MONDAY + timedelta(hours=1), scheduled={})
    )

    repo = SqlAlchemyPromiseStatusRepository(db)
    assert await repo.get_lot_statuses_by_lot_ids([lot_id]) == []


async def test_a_walk_never_loads_the_completed_lots(
    db: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Completed lots keep their promise for good, so loading them would
    make every walk slower than the one before."""
    project = await _project(db)
    lot_id, order_id = await _lot_with_order(db, project)
    await build_refresh_promises(db).execute(_outcome(order_id, MONDAY + timedelta(hours=2)))
    await db.execute(
        update(ProductionLotOrmModel)
        .where(ProductionLotOrmModel.id == lot_id)
        .values(status="completed")
    )
    await db.commit()
    loaded: list[int] = []
    get_by_ids = SqlAlchemyProductionLotRepository.get_by_ids

    async def recording(
        self: SqlAlchemyProductionLotRepository, ids: list[int], **options: bool
    ) -> list[ProductionLot]:
        loaded.extend(ids)
        return await get_by_ids(self, ids, **options)

    monkeypatch.setattr(SqlAlchemyProductionLotRepository, "get_by_ids", recording)

    await build_refresh_promises(db).execute(
        WalkOutcome(walk_at=MONDAY + timedelta(hours=1), scheduled={})
    )

    assert loaded == []


async def test_the_reads_carry_the_promise(db: AsyncSession, auth_client) -> None:
    project = await _project(db)
    lot_id, order_id = await _lot_with_order(db, project, target=date(2026, 3, 1))
    await build_refresh_promises(db).execute(_outcome(order_id, MONDAY + timedelta(hours=2)))
    client = await auth_client(permissions=[])

    lot = (await client.get(f"/api/v1/web/production-lots/{lot_id}")).json()
    assert lot["promise"]["status"] == "red"
    page = (await client.get("/api/v1/web/production-lots/", params={"limit": 10})).json()
    assert [item["promise"]["status"] for item in page["items"]] == ["red"]
    response = await client.get(f"/api/v1/web/production-promises/projects/{project.id}")
    assert response.status_code == 200, response.text
    assert response.json()["deciding_lot_id"] == lot_id
    exceptions = (await client.get("/api/v1/web/production-exceptions/")).json()
    assert [row["lot_id"] for row in exceptions if row["kind"] == "promise_red"] == [lot_id]


async def test_a_project_without_a_promise_reads_null(db: AsyncSession, auth_client) -> None:
    project = await _project(db)
    await db.commit()
    client = await auth_client(permissions=[])

    response = await client.get(f"/api/v1/web/production-promises/projects/{project.id}")

    assert response.status_code == 200
    assert response.json() is None


async def test_the_digest_reaches_the_planners_once_a_day(db: AsyncSession, create_user) -> None:
    guard = FakeReplayGuard()
    project = await _project(db)
    _lot_id, order_id = await _lot_with_order(db, project, target=date(2026, 3, 1))
    await build_refresh_promises(db).execute(_outcome(order_id, MONDAY + timedelta(hours=2)))
    planner = await create_user(
        username="planner",
        email="planner@example.com",
        permissions=[Permission.WRITE_PRODUCTION_PLAN],
    )
    await create_user(username="floor", email="floor@example.com", permissions=[])
    early = datetime(2026, 3, 2, 5, 30, tzinfo=ZONE)
    morning = datetime(2026, 3, 2, 6, 5, tzinfo=ZONE)

    assert await build_send_promise_digest(db, None, guard).execute(now=early) == 0
    assert await build_send_promise_digest(db, None, guard).execute(now=morning) == 1
    assert await build_send_promise_digest(db, None, guard).execute(now=morning) == 0

    rows = (
        await db.scalars(
            select(NotificationOrmModel).where(NotificationOrmModel.type == "promise_digest")
        )
    ).all()
    assert [row.user_id for row in rows] == [planner.id]
    assert "1 red" in rows[0].message


async def test_a_tick_after_the_digest_reads_no_lot(
    db: AsyncSession, create_user, monkeypatch: pytest.MonkeyPatch
) -> None:
    guard = FakeReplayGuard()
    project = await _project(db)
    lot_id, order_id = await _lot_with_order(db, project, target=date(2026, 3, 1))
    await build_refresh_promises(db).execute(_outcome(order_id, MONDAY + timedelta(hours=2)))
    await create_user(
        username="planner",
        email="planner@example.com",
        permissions=[Permission.WRITE_PRODUCTION_PLAN],
    )
    morning = datetime(2026, 3, 2, 6, 5, tzinfo=ZONE)
    reads: list[tuple[list[int], dict[str, bool]]] = []
    get_by_ids = SqlAlchemyProductionLotRepository.get_by_ids

    async def recording(
        self: SqlAlchemyProductionLotRepository, ids: list[int], **options: bool
    ) -> list[ProductionLot]:
        reads.append((ids, options))
        return await get_by_ids(self, ids, **options)

    monkeypatch.setattr(SqlAlchemyProductionLotRepository, "get_by_ids", recording)

    assert await build_send_promise_digest(db, None, guard).execute(now=morning) == 1
    assert reads == [([lot_id], {"facts_only": True})]
    lot_number = await db.scalar(
        select(ProductionLotOrmModel.lot_number).where(ProductionLotOrmModel.id == lot_id)
    )
    message = await db.scalar(
        select(NotificationOrmModel.message).where(NotificationOrmModel.type == "promise_digest")
    )
    assert lot_number and message and lot_number in message

    later = morning + timedelta(minutes=5)
    assert await build_send_promise_digest(db, None, guard).execute(now=later) == 0
    assert len(reads) == 1


async def test_clearing_the_notifications_does_not_bring_the_digest_back(
    db: AsyncSession, create_user
) -> None:
    guard = FakeReplayGuard()
    project = await _project(db)
    _lot_id, order_id = await _lot_with_order(db, project, target=date(2026, 3, 1))
    await build_refresh_promises(db).execute(_outcome(order_id, MONDAY + timedelta(hours=2)))
    await create_user(
        username="planner",
        email="planner@example.com",
        permissions=[Permission.WRITE_PRODUCTION_PLAN],
    )
    morning = datetime(2026, 3, 2, 6, 5, tzinfo=ZONE)
    assert await build_send_promise_digest(db, None, guard).execute(now=morning) == 1

    await db.execute(delete(NotificationOrmModel))
    await db.commit()

    later = morning + timedelta(minutes=5)
    assert await build_send_promise_digest(db, None, guard).execute(now=later) == 0
    assert (await db.scalars(select(NotificationOrmModel))).all() == []
    next_day = morning + timedelta(days=1)
    assert await build_send_promise_digest(db, None, guard).execute(now=next_day) == 1


async def test_a_planner_added_after_the_digest_gets_the_next_one(
    db: AsyncSession, create_user
) -> None:
    guard = FakeReplayGuard()
    project = await _project(db)
    _lot_id, order_id = await _lot_with_order(db, project, target=date(2026, 3, 1))
    await build_refresh_promises(db).execute(_outcome(order_id, MONDAY + timedelta(hours=2)))
    planner = [Permission.WRITE_PRODUCTION_PLAN]
    await create_user(username="first", email="first@example.com", permissions=planner)
    morning = datetime(2026, 3, 2, 6, 5, tzinfo=ZONE)
    assert await build_send_promise_digest(db, None, guard).execute(now=morning) == 1

    await create_user(username="second", email="second@example.com", permissions=planner)

    later = morning + timedelta(hours=1)
    assert await build_send_promise_digest(db, None, guard).execute(now=later) == 0
    assert (
        await build_send_promise_digest(db, None, guard).execute(now=morning + timedelta(days=1))
        == 2
    )


async def _events(db: AsyncSession, event_type: str) -> list[EventOutboxOrmModel]:
    return list(
        (
            await db.scalars(
                select(EventOutboxOrmModel).where(EventOutboxOrmModel.event_type == event_type)
            )
        ).all()
    )
