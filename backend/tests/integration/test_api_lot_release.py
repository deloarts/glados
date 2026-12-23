"""
The release of lots and the expected setup over HTTP on SQLite: the
release candidates and releasing them with the planning permission, which
leaves their orders to the next extension of the commitment; the schedule
walk releasing what the release mode releases; a drop on the board
releasing its lot; entering, clearing and refusing an expected setup; and
the release mode as a planning setting.
"""

from dataclasses import replace
from datetime import UTC
from datetime import datetime
from datetime import timedelta
from typing import Any

from sqlalchemy.orm import Session

from src.modules.fulfillment.adapters.inbound.api.deps.production import build_schedule_walk
from src.modules.fulfillment.adapters.inbound.api.deps.production import (
    get_fulfillment_settings_repo,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories.production_lot_repository import (
    SqlAlchemyProductionLotRepository,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories.production_order_repository import (
    SqlAlchemyProductionOrderRepository,
)
from src.modules.fulfillment.domain.value_objects.release_mode import ReleaseMode
from src.modules.platform.domain.value_objects.permission import Permission
from tests.integration import _lifecycle_seed as seed
from tests.integration.lifecycle_matrix._shapes import WEB
from tests.integration.test_api_auto_plan_stream import _seed_production_settings  # noqa: F401
from tests.integration.test_api_place_production_order import PLANNER
from tests.integration.test_api_place_production_order import _working_day
from tests.integration.test_api_production_machine_status import _seed_machine
from tests.integration.test_api_production_state_machine import _seed_lot_with_internal_order

RELEASES = f"{WEB}/production-schedule/releases"


async def _released_at(db: Session, lot_id: int) -> datetime | None:
    db.expire_all()
    lot = await SqlAlchemyProductionLotRepository(db).get_by_id(lot_id)
    assert lot is not None
    return lot.released_at


async def _waiting_lot(
    db: Session,
    *,
    order_status: str = "queued",
    sequences: tuple[int, ...] = (1,),
    **order_values: Any,
) -> tuple[int, list[int]]:
    """An unreleased lot without a linked demand, so its material only has an
    assumed date, with one order per queue place on machine 1, the first
    starting an hour from now, inside any committed horizon."""
    lot = await seed.lot(db, "planned", released_at=None)
    position = await seed.position(db, lot, "internal", "pending")
    soon = datetime.now(UTC) + timedelta(hours=1)
    orders = [
        await seed.production_order(
            db,
            position,
            order_status,
            machine_id=1,
            queue_sequence=sequence,
            planned_start=soon + timedelta(hours=index),
            planned_end=soon + timedelta(hours=index + 1),
            **order_values,
        )
        for index, sequence in enumerate(sequences)
    ]
    await seed.settle(db)
    return lot.id, [order.id for order in orders]


async def test_a_planner_releases_a_candidate_and_its_order_waits_for_the_next_extension(
    db: Session, auth_client
) -> None:
    lot_id, [order_id] = await _waiting_lot(db)
    floor = await auth_client(
        permissions=[Permission.WRITE_PRODUCTION_ORDERS],
        username="floor",
        email="floor@example.com",
    )
    planner = await auth_client(permissions=PLANNER)

    [candidate] = (await planner.get(RELEASES)).json()

    assert (candidate["lot_id"], candidate["material"], candidate["ready"]) == (
        lot_id,
        "assumed",
        False,
    )
    refused = await floor.post(RELEASES, json={"lot_ids": [lot_id]})
    assert refused.status_code == 403, refused.text

    released = await planner.post(RELEASES, json={"lot_ids": [lot_id]})

    assert released.status_code == 200, released.text
    assert released.json() == {"released": 1}
    assert await _released_at(db, lot_id) is not None
    stored = await SqlAlchemyProductionOrderRepository(db).get_by_id(order_id)
    assert stored is not None and stored.committed_plan_id is None and stored.lot_released
    assert (await planner.get(RELEASES)).json() == []
    again = await planner.post(RELEASES, json={"lot_ids": [lot_id]})
    assert again.json() == {"released": 0}


async def test_releasing_an_unknown_lot_answers_404(auth_client) -> None:
    planner = await auth_client(permissions=PLANNER)

    response = await planner.post(RELEASES, json={"lot_ids": [987654]})

    assert response.status_code == 404, response.text


async def test_the_walk_releases_what_the_release_mode_releases(db: Session) -> None:
    rework, _position, _order = await _seed_lot_with_internal_order(db, 1, with_machine=True)
    waiting_id, _orders = await _waiting_lot(db, sequences=(5,))

    await build_schedule_walk(db).walk_covering(None)

    # Automatic: a rework lot needs no raw material and is released, a lot
    # whose material has no date is not.
    assert await _released_at(db, rework.id) is not None
    assert await _released_at(db, waiting_id) is None

    settings = get_fulfillment_settings_repo(db)
    await settings.save_planning(
        replace(await settings.get_planning(), release_mode=ReleaseMode.OFF)
    )
    await db.commit()
    await build_schedule_walk(db).walk_covering(None)

    assert await _released_at(db, waiting_id) is not None
    lot = await SqlAlchemyProductionLotRepository(db).get_by_id(waiting_id)
    assert lot is not None and lot.released_by_id is None


async def test_a_drop_on_a_day_releases_the_orders_lot(db: Session, auth_client) -> None:
    client = await auth_client(permissions=PLANNER)
    lot_id, [order_id] = await _waiting_lot(db)
    target = await _seed_machine(db, 1, "RELEASE-TARGET")

    placed = await client.put(
        f"{WEB}/production-orders/{order_id}/placement",
        json={
            "machine_id": target.id,
            "day": _working_day().isoformat(),
            "expected_edit_version": 0,
        },
    )

    assert placed.status_code == 200, placed.text
    assert placed.json()["lot_released"] is True
    assert await _released_at(db, lot_id) is not None


async def test_an_expected_setup_records_the_order_before_it_and_can_be_cleared(
    db: Session, auth_client
) -> None:
    _lot_id, [first_id, second_id] = await _waiting_lot(db, sequences=(1, 2))
    client = await auth_client(permissions=[Permission.WRITE_PRODUCTION_ORDERS])
    url = f"{WEB}/production-orders/{second_id}/expected-setup"

    entered = await client.put(url, json={"expected_setup_minutes": 45, "expected_edit_version": 0})

    assert entered.status_code == 200, entered.text
    body = entered.json()
    assert (body["expected_setup_minutes"], body["expected_setup_predecessor_order_id"]) == (
        45,
        first_id,
    )

    cleared = await client.put(
        url, json={"expected_setup_minutes": None, "expected_edit_version": 1}
    )

    assert cleared.status_code == 200, cleared.text
    assert (
        cleared.json()["expected_setup_minutes"],
        cleared.json()["expected_setup_predecessor_order_id"],
    ) == (None, None)


async def test_an_expected_setup_needs_a_queued_order_and_the_right_to_update_it(
    db: Session, auth_client
) -> None:
    _lot_id, [canceled_id] = await _waiting_lot(db, order_status="canceled", canceled_at=seed.NOW)
    writer = await auth_client(permissions=[Permission.WRITE_PRODUCTION_ORDERS])
    reader = await auth_client(permissions=[], username="reader", email="reader@example.com")
    url = f"{WEB}/production-orders/{canceled_id}/expected-setup"
    body = {"expected_setup_minutes": 30, "expected_edit_version": 0}

    assert (await reader.put(url, json=body)).status_code == 403
    refused = await writer.put(url, json=body)
    assert refused.status_code == 422, refused.text


async def test_the_release_mode_is_a_planning_setting(auth_client) -> None:
    admin = await auth_client(permissions=[Permission.READ_SETTINGS, Permission.WRITE_SETTINGS])
    url = f"{WEB}/admin/settings/planning"

    assert (await admin.get(url)).json()["release_mode"] == "automatic"
    changed = await admin.put(url, json={"release_mode": "manual"})

    assert changed.status_code == 200, changed.text
    assert (await admin.get(url)).json()["release_mode"] == "manual"
    assert (await admin.put(url, json={"release_mode": "sometimes"})).status_code == 422
