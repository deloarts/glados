"""
Crews, shifts, people and machine planning over HTTP on SQLite: what a
holder of write:crews may change, what a crew's lead with
write:crew_capacity may change and what not, the absences, the machine's
planning row with its defaults, and the crew load the schedule board
returns for a dated order. The lot of the board test is seeded with the
stored status the walk reads, so the lifecycle drift check is waived for
this module.
"""

from datetime import datetime
from datetime import timedelta
from zoneinfo import ZoneInfo

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.bootstrap.adapters.outbound.persistence.repositories.admin_settings_repository import (
    SqlAlchemyAdminSettingsRepository,
)
from src.modules.fulfillment.adapters.outbound.persistence.models.lot_step_model import (
    LotStepOrmModel,
)
from src.modules.fulfillment.domain.entities.admin_settings.production import (
    AdminProductionSettings,
)
from src.modules.platform.const import SERVER_DEFAULT_TIMEZONE
from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.value_objects.permission import Permission
from tests.integration import _lifecycle_seed as seed

from .conftest import auth_headers

API = "/api/v1/web"
WEEKDAYS = {str(d): ([{"start": "06:00", "minutes": 600}] if d < 5 else []) for d in range(7)}
NO_HOURS = {str(d): [] for d in range(7)}

pytestmark = pytest.mark.usefixtures("allow_lifecycle_drift")


async def _as(client: httpx.AsyncClient, user: User) -> httpx.AsyncClient:
    client.headers.update(await auth_headers(user))
    return client


async def _people(create_user):
    planner = await create_user(
        username="planner",
        email="planner@example.com",
        permissions=[
            Permission.WRITE_CREWS,
            Permission.WRITE_FABRICATION_METHODS,
            Permission.WRITE_MACHINES,
        ],
    )
    lead = await create_user(
        username="lead", email="lead@example.com", permissions=[Permission.WRITE_CREW_CAPACITY]
    )
    worker = await create_user(username="worker", email="worker@example.com")
    other = await create_user(username="other", email="other@example.com")
    return planner, lead, worker, other


def _crew_body(method_id: int, *members: tuple[int, bool], name: str = "Milling") -> dict:
    return {
        "name": name,
        "members": [{"user_id": u, "is_lead": lead} for u, lead in members],
        "fabrication_method_ids": [method_id],
    }


async def _setup(client, planner, lead, worker) -> tuple[int, int, int]:
    await _as(client, planner)
    method = await client.post(
        f"{API}/fabrication-methods/", json={"name": {"enGB": "Milling"}, "persons_required": 2}
    )
    assert method.status_code == 201, method.text
    assert method.json()["persons_required"] == 2
    shift = await client.post(f"{API}/shifts/", json={"name": "Early", "weekly_hours": WEEKDAYS})
    assert shift.status_code == 201, shift.text
    assert shift.json()["weekly_minutes"] == 5 * 600
    crew = await client.post(
        f"{API}/crews/",
        json=_crew_body(method.json()["id"], (lead.id, True), (worker.id, False)),
    )
    assert crew.status_code == 201, crew.text
    return method.json()["id"], shift.json()["id"], crew.json()["id"]


async def test_a_lead_changes_members_and_presence_but_nothing_else(client, create_user) -> None:
    planner, lead, worker, other = await _people(create_user)
    method_id, shift_id, crew_id = await _setup(client, planner, lead, worker)

    await _as(client, lead)
    added = await client.put(
        f"{API}/crews/{crew_id}",
        json=_crew_body(method_id, (lead.id, True), (worker.id, False), (other.id, False)),
    )
    assert added.status_code == 200, added.text
    assert sorted(m["user_id"] for m in added.json()["members"]) == sorted(
        [lead.id, worker.id, other.id]
    )
    renamed = await client.put(
        f"{API}/crews/{crew_id}",
        json=_crew_body(method_id, (lead.id, True), (worker.id, False), name="Turning"),
    )
    assert renamed.status_code == 403
    promoted = await client.put(
        f"{API}/crews/{crew_id}", json=_crew_body(method_id, (lead.id, True), (worker.id, True))
    )
    assert promoted.status_code == 403

    shifted = await client.put(
        f"{API}/crew-people/{worker.id}",
        json={"default_shift_id": shift_id, "plannable_share": 70},
    )
    assert shifted.status_code == 200, shifted.text
    assert shifted.json()["default_shift_id"] == shift_id
    share = await client.put(
        f"{API}/crew-people/{worker.id}",
        json={"default_shift_id": shift_id, "plannable_share": 50},
    )
    assert share.status_code == 403

    absence = await client.put(
        f"{API}/crew-people/{worker.id}/absences", json={"absence_date": "2026-03-02"}
    )
    assert absence.status_code == 200, absence.text
    listed = await client.get(
        f"{API}/crew-people/absences", params={"date_from": "2026-03-01", "date_to": "2026-03-31"}
    )
    assert [a["user_id"] for a in listed.json()] == [worker.id]
    await _as(client, other)
    refused = await client.put(
        f"{API}/crew-people/{worker.id}/absences", json={"absence_date": "2026-03-03"}
    )
    assert refused.status_code == 403
    await _as(client, lead)
    deleted = await client.delete(f"{API}/crew-people/absences/{absence.json()['id']}")
    assert deleted.status_code == 204

    people = (await client.get(f"{API}/crew-people/")).json()
    assert {p["user_id"]: p["crew_ids"] for p in people} == {
        lead.id: [crew_id],
        worker.id: [crew_id],
        other.id: [crew_id],
    }


async def test_a_crew_is_archived_restored_and_refuses_a_shared_account(
    client, create_user
) -> None:
    planner, lead, worker, _ = await _people(create_user)
    method_id, _, crew_id = await _setup(client, planner, lead, worker)

    await _as(client, planner)
    archived = await client.post(f"{API}/crews/{crew_id}/archive")
    assert archived.json()["archived"] is True
    assert (await client.get(f"{API}/crews/")).json()["total"] == 0
    assert (await client.post(f"{API}/crews/{crew_id}/restore")).json()["archived"] is False
    service = await create_user(
        username="robot", email="robot@example.com", is_service_account=True
    )
    refused = await client.post(f"{API}/crews/", json=_crew_body(method_id, (service.id, False)))
    assert refused.status_code == 422


async def test_a_machine_reads_its_planning_defaults_until_set(client, create_user) -> None:
    planner, *_ = await _people(create_user)
    await _as(client, planner)
    machine = await client.post(
        f"{API}/production-machines/", json={"internal_name": "MILL-1", "vendor": "V", "model": "M"}
    )
    machine_id = machine.json()["id"]

    defaults = (await client.get(f"{API}/production-machines/{machine_id}/planning")).json()
    assert (
        defaults["tending_load"],
        defaults["default_unattended_share"],
        defaults["plannable_share"],
    ) == (100, 0, 90)
    body = {
        "tending_load": 50,
        "default_unattended_share": 20,
        "plannable_share": 80,
        "unattended_weekly_hours": NO_HOURS,
    }
    saved = await client.put(f"{API}/production-machines/{machine_id}/planning", json=body)
    assert saved.status_code == 200, saved.text
    assert saved.json()["tending_load"] == 50
    viewer = await create_user(username="viewer", email="viewer@example.com")
    await _as(client, viewer)
    refused = await client.put(f"{API}/production-machines/{machine_id}/planning", json=body)
    assert refused.status_code == 403


async def test_the_board_counts_the_people_minutes_of_a_dated_order(
    client, create_user, db: AsyncSession
) -> None:
    planner, lead, worker, _ = await _people(create_user)
    method_id, shift_id, _ = await _setup(client, planner, lead, worker)
    await _as(client, planner)
    machine = await client.post(
        f"{API}/production-machines/",
        json={
            "internal_name": "MILL-1",
            "vendor": "V",
            "model": "M",
            "fabrication_method_ids": [method_id],
        },
    )
    machine_id = machine.json()["id"]
    await client.put(
        f"{API}/production-machines/{machine_id}/planning",
        json={
            "tending_load": 50,
            "default_unattended_share": 0,
            "plannable_share": 90,
            "unattended_weekly_hours": NO_HOURS,
        },
    )
    # The method needs two people at once, so both work the shift.
    for person in (lead, worker):
        await client.put(
            f"{API}/crew-people/{person.id}",
            json={"default_shift_id": shift_id, "plannable_share": 100},
        )
    # The machine works the default week, Monday to Friday from 08:00.
    await SqlAlchemyAdminSettingsRepository(db).save_production(
        AdminProductionSettings(
            id=1,
            production_order_number_format="PON-{seq:05d}",
            default_weekly_hours={0: 480, 1: 480, 2: 480, 3: 480, 4: 480, 5: 0, 6: 0},
            default_external_lead_days=0,
            response_time_days=0,
            require_qa=False,
        )
    )
    # A rework lot counts its material as there, so the walk dates the order.
    lot = await seed.lot(db, "planned", source_made_item_id=1)
    position = await seed.position(db, lot, "internal", "ordered_or_queued")
    await seed.add(
        db,
        LotStepOrmModel(
            created=datetime.now().astimezone(),
            sequence=1,
            creator_id=1,
            lot_id=lot.id,
            position_id=position.id,
            role="fabrication",
            fabrication_method_id=method_id,
            estimated_setup_minutes=30,
            estimated_minutes_per_piece=3,
            unattended_share=50,
        ),
    )
    await seed.production_order(
        db,
        position,
        "queued",
        machine_id=machine_id,
        queue_sequence=1,
        estimated_duration_minutes=60,
    )
    await db.commit()
    today = datetime.now(ZoneInfo(SERVER_DEFAULT_TIMEZONE)).date()

    board = await client.get(
        f"{API}/production-schedule/",
        params={
            "date_from": today.isoformat(),
            "date_to": (today + timedelta(days=13)).isoformat(),
        },
    )

    assert board.status_code == 200, board.text
    [crew] = board.json()["crew_load"]["crews"]
    # 30 setup plus 30 processing, half unattended and half tended: 37.5
    # minutes for each of the two people the method needs.
    assert crew["four_weeks_demand_minutes"] == 75
    assert crew["four_weeks_available_minutes"] > 0
    steps = (await client.get(f"{API}/production-lots/{lot.id}")).json()["steps"]
    assert [s["unattended_share"] for s in steps] == [50]


async def test_a_deactivated_member_stays_and_the_crew_can_still_be_saved(
    client, create_user
) -> None:
    planner, lead, worker, _other = await _people(create_user)
    method_id, _shift_id, crew_id = await _setup(client, planner, lead, worker)
    admin = await create_user(
        username="boss", email="boss@example.com", permissions=[Permission.WRITE_SETTINGS]
    )
    await _as(client, admin)
    gone = await client.put(f"{API}/users/{worker.id}", json={"is_active": False})
    assert gone.status_code == 200, gone.text
    await _as(client, planner)

    body = _crew_body(method_id, (lead.id, True), (worker.id, False), name="Mills")
    saved = await client.put(f"{API}/crews/{crew_id}", json=body)

    assert saved.status_code == 200, saved.text
    active = {m["user_id"]: m["is_active"] for m in saved.json()["members"]}
    assert active == {lead.id: True, worker.id: False}
    newcomer = _crew_body(method_id, (worker.id, False), name="New")
    assert (await client.post(f"{API}/crews/", json=newcomer)).status_code != 201
