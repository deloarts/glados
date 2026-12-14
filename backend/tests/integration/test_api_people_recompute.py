"""
The writes of what only the engine reads ask for a recompute after their
commit through PeopleRecompute, which runs it in the experimental scheduler
mode only (its own unit test covers the mode): crews, shifts, a person's
planning, absences, shift exceptions and a machine's planning.
"""

import pytest

from src.modules.fulfillment.application.services.schedule_recompute_helpers import PeopleRecompute

from .test_api_person_shift_exceptions import API
from .test_api_person_shift_exceptions import MONDAY
from .test_api_person_shift_exceptions import _as
from .test_api_person_shift_exceptions import _setup


@pytest.fixture
def requests(monkeypatch) -> list[int]:
    calls: list[int] = []

    async def counted(self: PeopleRecompute) -> object:
        calls.append(1)
        return None

    monkeypatch.setattr(PeopleRecompute, "execute_all", counted)
    return calls


async def test_crew_and_people_writes_ask_for_a_recompute(client, create_user, requests) -> None:
    # The setup creates two shifts and a crew and sets a person's planning.
    _planner, lead, worker, early_id, _late_id = await _setup(client, create_user)
    assert len(requests) == 4

    await _as(client, lead)
    exception = await client.put(
        f"{API}/crew-people/{worker.id}/shift-exceptions",
        json={"exception_date": MONDAY, "extra_minutes": 60},
    )
    assert exception.status_code == 200, exception.text
    absence = await client.put(
        f"{API}/crew-people/{worker.id}/absences",
        json={"absence_date": MONDAY, "minutes": 120},
    )
    assert absence.status_code == 200, absence.text
    week = await client.put(
        f"{API}/crew-people/{worker.id}/shift-exceptions/week",
        json={"week_date": MONDAY, "shift_id": early_id},
    )
    assert week.status_code == 200, week.text

    assert len(requests) == 7
