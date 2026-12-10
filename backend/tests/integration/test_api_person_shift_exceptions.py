"""
A person's shift exceptions over HTTP on SQLite: a lead enters and changes
one per day, a day without shift hours is refused, the week action sets a
shift on the days it has hours and keeps the extra minutes, a named shift
opens a plant holiday that the week action skips, an archived shift is kept
but not newly named, somebody who is neither a lead nor holds write:crews is
refused, and a deleted exception is gone.
"""

import httpx

from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.value_objects.permission import Permission

from .conftest import auth_headers

API = "/api/v1/web"
# Monday to Friday from 06:00, and a late shift on Monday to Thursday only.
WEEKDAYS = {str(d): ([{"start": "06:00", "minutes": 480}] if d < 5 else []) for d in range(7)}
LATE = {str(d): ([{"start": "14:00", "minutes": 480}] if d < 4 else []) for d in range(7)}
MONDAY = "2026-03-02"
SATURDAY = "2026-03-07"


async def _as(client: httpx.AsyncClient, user: User) -> httpx.AsyncClient:
    client.headers.update(await auth_headers(user))
    return client


async def _setup(client, create_user) -> tuple[User, User, User, int, int]:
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
    await _as(client, planner)
    method = await client.post(f"{API}/fabrication-methods/", json={"name": {"enGB": "Milling"}})
    early = await client.post(f"{API}/shifts/", json={"name": "Early", "weekly_hours": WEEKDAYS})
    late = await client.post(f"{API}/shifts/", json={"name": "Late", "weekly_hours": LATE})
    crew = await client.post(
        f"{API}/crews/",
        json={
            "name": "Milling",
            "members": [{"user_id": lead.id, "is_lead": True}, {"user_id": worker.id}],
            "fabrication_method_ids": [method.json()["id"]],
        },
    )
    assert crew.status_code == 201, crew.text
    shifted = await client.put(
        f"{API}/crew-people/{worker.id}",
        json={"default_shift_id": early.json()["id"], "plannable_share": 70},
    )
    assert shifted.status_code == 200, shifted.text
    return planner, lead, worker, early.json()["id"], late.json()["id"]


async def test_a_lead_enters_and_changes_a_shift_exception_per_day(client, create_user) -> None:
    _, lead, worker, _, late_id = await _setup(client, create_user)
    await _as(client, lead)
    url = f"{API}/crew-people/{worker.id}/shift-exceptions"

    first = await client.put(url, json={"exception_date": MONDAY, "extra_minutes": 60})
    assert first.status_code == 200, first.text
    again = await client.put(
        url, json={"exception_date": MONDAY, "shift_id": late_id, "extra_minutes": 30}
    )
    assert again.status_code == 200, again.text
    assert again.json()["id"] == first.json()["id"]
    assert (again.json()["shift_id"], again.json()["extra_minutes"]) == (late_id, 30)

    weekend = await client.put(url, json={"exception_date": SATURDAY, "extra_minutes": 60})
    assert weekend.status_code == 422
    assert weekend.json()["code"] == "ShiftExceptionWithoutShiftError"
    empty = await client.put(url, json={"exception_date": SATURDAY})
    assert empty.status_code == 422
    # The late shift has no Saturday hours, so naming it would hide a day off.
    named = await client.put(url, json={"exception_date": SATURDAY, "shift_id": late_id})
    assert named.status_code == 422
    assert named.json()["code"] == "ShiftExceptionWithoutShiftError"

    listed = await client.get(
        f"{API}/crew-people/shift-exceptions",
        params={"date_from": MONDAY, "date_to": "2026-03-08", "user_id": worker.id},
    )
    assert [e["exception_date"] for e in listed.json()] == [MONDAY]
    assert listed.json()[0]["entered_by_full_name"] != ""


async def test_the_week_action_sets_the_shift_on_its_days_and_keeps_the_minutes(
    client, create_user
) -> None:
    planner, _, worker, _, late_id = await _setup(client, create_user)
    await _as(client, planner)
    await client.put(
        f"{API}/crew-people/{worker.id}/shift-exceptions",
        json={"exception_date": "2026-03-03", "extra_minutes": 45},
    )
    await client.put(
        f"{API}/crew-people/{worker.id}/shift-exceptions",
        json={"exception_date": "2026-03-06", "extra_minutes": 15},
    )

    week = await client.put(
        f"{API}/crew-people/{worker.id}/shift-exceptions/week",
        json={"week_date": "2026-03-04", "shift_id": late_id},
    )

    assert week.status_code == 200, week.text
    by_day = {e["exception_date"]: (e["shift_id"], e["extra_minutes"]) for e in week.json()}
    assert by_day == {
        "2026-03-02": (late_id, None),
        "2026-03-03": (late_id, 45),
        "2026-03-04": (late_id, None),
        "2026-03-05": (late_id, None),
        # The late shift has no hours on Friday, so that day stays as it was.
        "2026-03-06": (None, 15),
    }


async def test_a_named_shift_opens_a_holiday_that_the_week_action_skips(
    client, create_user
) -> None:
    planner, _, worker, _, late_id = await _setup(client, create_user)
    await _as(client, planner)
    holiday = await client.post(
        f"{API}/holidays/",
        json={
            "name": "Plant day",
            "category": "public_holiday",
            "start_date": "2026-03-04",
            "end_date": "2026-03-04",
        },
    )
    assert holiday.status_code == 201, holiday.text
    url = f"{API}/crew-people/{worker.id}/shift-exceptions"

    week = await client.put(f"{url}/week", json={"week_date": MONDAY, "shift_id": late_id})
    extra = await client.put(url, json={"exception_date": "2026-03-04", "extra_minutes": 60})
    named = await client.put(url, json={"exception_date": "2026-03-04", "shift_id": late_id})

    assert week.status_code == 200, week.text
    assert [e["exception_date"] for e in week.json()] == ["2026-03-02", "2026-03-03", "2026-03-05"]
    assert extra.status_code == 422
    assert extra.json()["code"] == "ShiftExceptionWithoutShiftError"
    assert named.status_code == 200, named.text


async def test_an_archived_shift_is_kept_but_not_newly_named(client, create_user) -> None:
    planner, _, worker, _, late_id = await _setup(client, create_user)
    await _as(client, planner)
    url = f"{API}/crew-people/{worker.id}/shift-exceptions"
    kept = await client.put(
        url, json={"exception_date": MONDAY, "shift_id": late_id, "extra_minutes": 30}
    )
    assert kept.status_code == 200, kept.text
    archived = await client.post(f"{API}/shifts/{late_id}/archive")
    assert archived.status_code == 200, archived.text

    again = await client.put(
        url, json={"exception_date": MONDAY, "shift_id": late_id, "extra_minutes": 60}
    )
    new_day = await client.put(url, json={"exception_date": "2026-03-03", "shift_id": late_id})
    week = await client.put(f"{url}/week", json={"week_date": MONDAY, "shift_id": late_id})

    assert again.status_code == 200, again.text
    assert again.json()["extra_minutes"] == 60
    assert new_day.status_code == 409
    assert new_day.json()["code"] == "ShiftArchivedError"
    assert week.status_code == 409


async def test_others_may_not_change_shift_exceptions(client, create_user) -> None:
    _, lead, worker, _, late_id = await _setup(client, create_user)
    other = await create_user(
        username="other", email="other@example.com", permissions=[Permission.WRITE_CREW_CAPACITY]
    )
    await _as(client, lead)
    saved = await client.put(
        f"{API}/crew-people/{worker.id}/shift-exceptions",
        json={"exception_date": MONDAY, "shift_id": late_id},
    )
    assert saved.status_code == 200, saved.text

    await _as(client, other)
    refused = await client.put(
        f"{API}/crew-people/{worker.id}/shift-exceptions",
        json={"exception_date": MONDAY, "extra_minutes": 30},
    )
    assert refused.status_code == 403
    refused_week = await client.put(
        f"{API}/crew-people/{worker.id}/shift-exceptions/week",
        json={"week_date": MONDAY, "shift_id": late_id},
    )
    assert refused_week.status_code == 403
    refused_delete = await client.delete(f"{API}/crew-people/shift-exceptions/{saved.json()['id']}")
    assert refused_delete.status_code == 403

    await _as(client, lead)
    deleted = await client.delete(f"{API}/crew-people/shift-exceptions/{saved.json()['id']}")
    assert deleted.status_code == 204
    gone = await client.get(
        f"{API}/crew-people/shift-exceptions", params={"date_from": MONDAY, "date_to": MONDAY}
    )
    assert gone.json() == []
