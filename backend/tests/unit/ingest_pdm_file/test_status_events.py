"""
The status events of an ingest. A status PDM changes is announced like one a
person changes in the web, so whoever listens to the event learns of both.
"""

from typing import Any

import pytest

from src.modules.catalogue.domain.events.bought_item_events import BoughtItemStatusChanged
from src.modules.catalogue.domain.events.made_item_events import MadeItemStatusChanged
from src.modules.catalogue.domain.value_objects.bought_item_status import BoughtItemCatalogueStatus
from src.modules.catalogue.domain.value_objects.data_source import DataSource
from src.modules.catalogue.domain.value_objects.made_item_status import MadeItemCatalogueStatus
from tests.unit.ingest_pdm_file._helpers import BOUGHT_VARIABLES
from tests.unit.ingest_pdm_file._helpers import MADE_VARIABLES
from tests.unit.ingest_pdm_file._helpers import OBSOLETE_STATE_ID
from tests.unit.ingest_pdm_file._helpers import RELEASED_STATE_ID
from tests.unit.ingest_pdm_file._helpers import make_bought_item
from tests.unit.ingest_pdm_file._helpers import make_made_item
from tests.unit.ingest_pdm_file._helpers import make_payload
from tests.unit.ingest_pdm_file.rig import Rig

_KINDS = ("made", "bought")
_EVENTS = (MadeItemStatusChanged, BoughtItemStatusChanged)


def _rig(kind: str, *, status: str = "active", linked: bool = True) -> Rig:
    link: dict[str, Any] = (
        {
            "data_source": DataSource.CAD,
            "vault_id": "V1",
            "pdm_file_id": 100,
            "pdm_file_version": 1,
        }
        if linked
        else {}
    )
    if kind == "made":
        made = make_made_item(1, part_number="CAD-1001", **link)
        made.status = MadeItemCatalogueStatus(status)
        return Rig(made_items=[made])
    bought = make_bought_item(1, part_number="CAD-2001", **link)
    bought.status = BoughtItemCatalogueStatus(status)
    return Rig(bought_items=[bought])


async def _changes(rig: Rig, kind: str, state_id: int) -> list[tuple[int, str, str, int]]:
    """Ingests the file and returns item, old and new status and actor of
    every status event."""
    variables = dict(MADE_VARIABLES if kind == "made" else BOUGHT_VARIABLES)
    await rig.use_case.execute(
        make_payload(kind=kind, state_id=state_id, file_version=2, variables=variables)
    )
    return [
        (e.item_id, e.old_status.value, e.new_status.value, e.actor_id)
        for e in rig.bus.published
        if isinstance(e, _EVENTS)
    ]


@pytest.mark.parametrize("kind", _KINDS)
async def test_a_flip_announces_the_new_status(kind: str) -> None:
    rig = _rig(kind)
    assert await _changes(rig, kind, OBSOLETE_STATE_ID) == [
        (1, "active", "inactive", rig.system_user.id)
    ]


@pytest.mark.parametrize("kind", _KINDS)
async def test_a_reactivation_in_place_announces_the_new_status(kind: str) -> None:
    rig = _rig(kind, status="inactive")
    assert await _changes(rig, kind, RELEASED_STATE_ID) == [
        (1, "inactive", "active", rig.system_user.id)
    ]


async def test_a_claim_that_reactivates_announces_the_new_status() -> None:
    rig = _rig("bought", status="inactive", linked=False)
    assert await _changes(rig, "bought", RELEASED_STATE_ID) == [
        (1, "inactive", "active", rig.system_user.id)
    ]


@pytest.mark.parametrize("kind", _KINDS)
async def test_an_unchanged_status_announces_nothing(kind: str) -> None:
    assert await _changes(_rig(kind), kind, RELEASED_STATE_ID) == []


@pytest.mark.parametrize("kind", _KINDS)
async def test_a_flip_to_the_status_the_item_has_announces_nothing(kind: str) -> None:
    assert await _changes(_rig(kind, status="inactive"), kind, OBSOLETE_STATE_ID) == []
