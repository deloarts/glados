"""
An item somebody edits while its PDM file is being read. The ingest reads
the row, asks PDM who released the file, and only then writes, so an edit
can be saved in between. The write starts from the row as it is stored by
then: the edit stays, and a change the rules decide on makes the ingest
decide again. The lock itself is proven on Postgres in
tests/pg/test_pdm_ingest_edit_races.py.
"""

import copy
from collections.abc import Awaitable
from collections.abc import Callable
from typing import Any

import pytest

from src.modules.catalogue.domain.value_objects.bought_item_status import BoughtItemCatalogueStatus
from src.modules.catalogue.domain.value_objects.data_source import DataSource
from src.modules.catalogue.domain.value_objects.made_item_status import MadeItemCatalogueStatus
from src.modules.catalogue.domain.value_objects.pdm_sync_state import PdmSyncState
from src.modules.external_data.domain.value_objects.pdm_file_sync_state import PdmFileSyncState
from tests.unit.ingest_pdm_file._helpers import BOUGHT_VARIABLES
from tests.unit.ingest_pdm_file._helpers import MADE_VARIABLES
from tests.unit.ingest_pdm_file._helpers import OBSOLETE_STATE_ID
from tests.unit.ingest_pdm_file._helpers import make_bought_item
from tests.unit.ingest_pdm_file._helpers import make_made_item
from tests.unit.ingest_pdm_file._helpers import make_payload
from tests.unit.ingest_pdm_file.fakes import FakePartNumberRegistry
from tests.unit.ingest_pdm_file.rig import Rig

_KINDS = ("made", "bought")
_LINK = {"data_source": DataSource.CAD, "vault_id": "V1", "pdm_file_id": 100}


def _linked_rig(kind: str) -> Rig:
    if kind == "made":
        return Rig(
            made_items=[make_made_item(1, part_number="CAD-1001", pdm_file_version=1, **_LINK)]
        )
    return Rig(
        bought_items=[make_bought_item(1, part_number="CAD-2001", pdm_file_version=1, **_LINK)]
    )


def _repo(rig: Rig, kind: str) -> Any:
    return rig.made_item_repo if kind == "made" else rig.bought_item_repo


def _payload(kind: str, **overrides: Any) -> Any:
    variables = dict(MADE_VARIABLES if kind == "made" else BOUGHT_VARIABLES)
    variables.update(overrides.pop("card", {}))
    return make_payload(kind=kind, variables=variables, **overrides)


def _edit(rig: Rig, kind: str, *, times: int = 1, **values: Any) -> Callable[[], Awaitable[None]]:
    """Somebody else's saved edit of item 1. The stored entity is replaced,
    never changed, since the ingest may still hold the one it read, and the
    commit keeps the edit through a rollback of the ingest."""
    left = [times]

    async def save() -> None:
        if not left[0]:
            return
        left[0] -= 1
        repo = _repo(rig, kind)
        edited = copy.deepcopy(await repo.get_by_id(1))
        for name, value in values.items():
            setattr(edited, name, value(edited) if callable(value) else value)
        await repo.save(edited)
        await rig.uow.commit()

    return save


def _after_first_read(repo: Any, kind: str, edit: Callable[[], Awaitable[None]]) -> None:
    """Runs `edit` right after the ingest read the row linked to the file,
    for the paths that do not ask PDM anything before their write."""
    name = "get_family_by_pdm_file" if kind == "made" else "get_by_pdm_file"
    read = getattr(repo, name)

    async def read_then_edit(vault_id: str, file_id: int) -> Any:
        found = await read(vault_id, file_id)
        await edit()
        return found

    setattr(repo, name, read_then_edit)


@pytest.mark.parametrize("kind", _KINDS)
async def test_a_status_flip_keeps_a_note_saved_while_pdm_was_asked(kind: str) -> None:
    rig = _linked_rig(kind)
    rig.pdm_gateway.meanwhile = _edit(rig, kind, note="bend before welding")

    outcome = await rig.use_case.execute(_payload(kind, state_id=OBSOLETE_STATE_ID, file_version=2))

    assert outcome.action == "status"
    stored = await _repo(rig, kind).get_by_id(1)
    assert stored.note == "bend before welding"
    assert stored.status == "inactive"
    assert stored.pdm_file_version == 2


@pytest.mark.parametrize(
    ("kind", "replaced"),
    [("made", MadeItemCatalogueStatus.REPLACED), ("bought", BoughtItemCatalogueStatus.REPLACED)],
)
async def test_the_flip_names_the_status_read_under_the_lock(kind: str, replaced: Any) -> None:
    rig = _linked_rig(kind)
    rig.pdm_gateway.meanwhile = _edit(rig, kind, status=replaced, successor_item_id=7)

    outcome = await rig.use_case.execute(_payload(kind, state_id=OBSOLETE_STATE_ID, file_version=2))

    assert "from 'replaced' to 'inactive'" in outcome.message
    stored = await _repo(rig, kind).get_by_id(1)
    assert stored.status == "inactive"
    assert stored.successor_item_id is None


@pytest.mark.parametrize("kind", _KINDS)
async def test_an_update_in_place_keeps_an_edit_saved_after_the_first_read(kind: str) -> None:
    rig = _linked_rig(kind)
    repo = _repo(rig, kind)
    _after_first_read(repo, kind, _edit(rig, kind, weblink="https://example.com/sheet"))
    outcome = await rig.use_case.execute(
        _payload(kind, file_version=2, card={"Glados.ArticleName": "Renamed"})
    )

    assert outcome.action in ("updated", "skipped")
    stored = await repo.get_by_id(1)
    assert stored.weblink == "https://example.com/sheet"
    assert stored.pdm_file_version == 2


@pytest.mark.parametrize("kind", _KINDS)
async def test_a_renumbering_keeps_an_edit_saved_after_the_first_read(kind: str) -> None:
    rig = _linked_rig(kind)
    repo = _repo(rig, kind)
    _after_first_read(repo, kind, _edit(rig, kind, weblink="https://example.com/sheet"))
    outcome = await rig.use_case.execute(
        _payload(kind, file_version=2, card={"PDM.PartNumber": "CAD-7777"})
    )

    assert "part number changed by PDM" in outcome.message
    stored = await repo.get_by_id(1)
    assert stored.part_number == "CAD-7777"
    assert stored.weblink == "https://example.com/sheet"


async def test_a_claim_keeps_an_edit_made_while_pdm_was_asked() -> None:
    rig = Rig(
        bought_items=[make_bought_item(1, part_number="OLD-1")],
        registry=FakePartNumberRegistry(preclaimed={"OLD-1": "bought"}),
    )
    rig.pdm_gateway.meanwhile = _edit(rig, "bought", note="ask for the coated one")

    outcome = await rig.use_case.execute(_payload("bought"))

    assert outcome.action == "claimed"
    stored = await rig.bought_item_repo.get_by_id(1)
    assert stored.note == "ask for the coated one"
    assert stored.part_number == "CAD-2001"
    assert rig.registry.entries == {"CAD-2001": "bought"}


async def test_a_claim_of_a_row_another_file_linked_meanwhile_is_decided_again() -> None:
    rig = Rig(bought_items=[make_bought_item(1, part_number="CAD-2001")])
    rig.pdm_gateway.meanwhile = _edit(
        rig, "bought", vault_id="V1", pdm_file_id=99, pdm_file_version=3
    )

    outcome = await rig.use_case.execute(_payload("bought"))

    assert outcome.action == "conflict"
    assert outcome.message == "part number linked to another PDM file (id 99)"
    stored = await rig.bought_item_repo.get_by_id(1)
    assert stored.pdm_file_id == 99


async def test_a_revision_keeps_an_edit_of_its_predecessor() -> None:
    rig = _linked_rig("made")
    rig.pdm_gateway.meanwhile = _edit(rig, "made", note="bend before welding")

    outcome = await rig.use_case.execute(
        _payload("made", file_version=2, card={"PDM.Revision": "B"})
    )

    assert outcome.action == "revised"
    predecessor = await rig.made_item_repo.get_by_id(1)
    assert predecessor.note == "bend before welding"
    assert predecessor.successor_item_id == outcome.item_id


@pytest.mark.parametrize("kind", _KINDS)
async def test_a_row_archived_meanwhile_is_decided_again(kind: str) -> None:
    rig = _linked_rig(kind)
    rig.pdm_gateway.meanwhile = _edit(rig, kind, archived=True)

    outcome = await rig.use_case.execute(_payload(kind, state_id=OBSOLETE_STATE_ID, file_version=2))

    assert outcome.action == "skipped"
    assert outcome.message == "obsolete state without a matching item"
    stored = await _repo(rig, kind).get_by_id(1)
    assert stored.archived
    assert stored.status == "active"


async def test_a_second_change_parks_the_file() -> None:
    rig = _linked_rig("made")
    await rig.use_case.execute(_payload("made", file_version=1, state_id=OBSOLETE_STATE_ID))
    await rig.use_case.execute(_payload("made", file_version=1))
    rig.pdm_gateway.meanwhile = _edit(
        rig, "made", times=2, revision=lambda item: item.revision + "x"
    )

    outcome = await rig.use_case.execute(
        _payload("made", state_id=OBSOLETE_STATE_ID, file_version=2)
    )

    assert outcome.action == "conflict"
    assert outcome.message == "the item was changed in Glados while the file was read"
    snapshot = await rig.snapshot_repo.get_by_file("V1", 100)
    assert snapshot.sync_state == PdmFileSyncState.CONFLICT.value
    assert snapshot.item_id == 1
    stored = await rig.made_item_repo.get_by_id(1)
    assert stored.status == "active"


@pytest.mark.parametrize("kind", _KINDS)
async def test_a_file_back_in_sync_keeps_an_edit(kind: str) -> None:
    rig = _linked_rig(kind)
    repo = _repo(rig, kind)
    (await repo.get_by_id(1)).pdm_sync_state = PdmSyncState.MISSING
    _after_first_read(repo, kind, _edit(rig, kind, note="bend before welding"))

    await rig.use_case.execute(_payload(kind, file_version=1))

    stored = await repo.get_by_id(1)
    assert stored.pdm_sync_state == PdmSyncState.SYNCED.value
    assert stored.note == "bend before welding"


@pytest.mark.parametrize("kind", _KINDS)
async def test_a_conflict_keeps_an_edit(kind: str) -> None:
    rig = _linked_rig(kind)
    await rig.registry.claim("CAD-7777", kind)
    await rig.uow.commit()
    repo = _repo(rig, kind)
    _after_first_read(repo, kind, _edit(rig, kind, note="bend before welding"))

    outcome = await rig.use_case.execute(
        _payload(kind, file_version=2, card={"PDM.PartNumber": "CAD-7777"})
    )

    assert outcome.action == "conflict"
    stored = await repo.get_by_id(1)
    assert stored.pdm_sync_state == PdmSyncState.CONFLICT.value
    assert stored.note == "bend before welding"


async def test_a_renamed_file_changes_the_snapshot_only() -> None:
    rig = _linked_rig("made")
    await rig.use_case.execute(_payload("made", file_version=2))
    before = copy.deepcopy(await rig.made_item_repo.get_by_id(1))

    outcome = await rig.use_case.execute(
        _payload("made", file_version=2, name="plate.sldprt", path="\\Made\\plate.sldprt")
    )

    assert outcome.action == "skipped"
    assert await rig.made_item_repo.get_by_id(1) == before
    snapshot = await rig.snapshot_repo.get_by_file("V1", 100)
    assert (snapshot.name, snapshot.path) == ("plate.sldprt", "\\Made\\plate.sldprt")
