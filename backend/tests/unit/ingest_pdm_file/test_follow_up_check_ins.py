"""
What a later check-in of a linked file keeps: the item's former part number
when PDM changes it back, the date and note of the release, the link of a
skipped file, and the row that is current while revision labels do not sort.
No database, no HTTP, in-memory fakes only.
"""

from datetime import UTC
from datetime import date
from datetime import datetime

import pytest

from src.modules.catalogue.domain.entities.made_item import MadeItem
from src.modules.catalogue.domain.value_objects.data_source import DataSource
from src.modules.catalogue.domain.value_objects.made_item_status import MadeItemCatalogueStatus
from src.modules.external_data.ports.outbound.pdm_gateway_port import PdmTransition
from tests.unit.ingest_pdm_file._helpers import BOUGHT_VARIABLES
from tests.unit.ingest_pdm_file._helpers import MADE_VARIABLES
from tests.unit.ingest_pdm_file._helpers import OBSOLETE_STATE_ID
from tests.unit.ingest_pdm_file._helpers import RELEASED_STATE_ID
from tests.unit.ingest_pdm_file._helpers import UNWATCHED_STATE_ID
from tests.unit.ingest_pdm_file._helpers import make_bought_item
from tests.unit.ingest_pdm_file._helpers import make_made_item
from tests.unit.ingest_pdm_file._helpers import make_payload
from tests.unit.ingest_pdm_file.fakes import FakePartNumberRegistry
from tests.unit.ingest_pdm_file.rig import Rig


def _linked(id: int = 1, **overrides: object) -> MadeItem:
    values: dict[str, object] = {
        "part_number": "CAD-1001",
        "revision": "A",
        "data_source": DataSource.CAD,
        "vault_id": "V1",
        "pdm_file_id": 100,
        "pdm_file_version": 1,
    }
    return make_made_item(id, **{**values, **overrides})


def _made(version: int, *, file_id: int = 100, state_id: int = RELEASED_STATE_ID, **variables: str):
    return make_payload(
        kind="made",
        file_id=file_id,
        file_version=version,
        state_id=state_id,
        variables={**MADE_VARIABLES, **variables},
    )


def _numbered(version: int, part_number: str, **kwargs: int):
    return _made(version, **kwargs, **{"PDM.PartNumber": part_number})


class TestNumberChangedBack:
    async def test_the_item_takes_its_former_number_again(self):
        registry = FakePartNumberRegistry({"CAD-1001": "made"})
        rig = Rig(made_items=[_linked()], registry=registry)
        await rig.use_case.execute(_numbered(2, "CAD-1010"))

        outcome = await rig.use_case.execute(_numbered(3, "CAD-1001"))

        assert outcome.action != "conflict"
        assert (await rig.made_item_repo.get_by_id(1)).part_number == "CAD-1001"
        assert registry.entries == {"CAD-1001": "made", "CAD-1010": "made"}

    async def test_a_bought_item_takes_its_former_number_again(self):
        item = make_bought_item(
            1,
            part_number="CAD-2001",
            data_source=DataSource.CAD,
            vault_id="V1",
            pdm_file_id=200,
            pdm_file_version=1,
        )
        rig = Rig(bought_items=[item], registry=FakePartNumberRegistry({"CAD-2001": "bought"}))
        for version, number in ((2, "CAD-2010"), (3, "CAD-2001")):
            await rig.use_case.execute(
                make_payload(
                    kind="bought",
                    file_id=200,
                    file_version=version,
                    variables={**BOUGHT_VARIABLES, "PDM.PartNumber": number},
                )
            )

        assert (await rig.bought_item_repo.get_by_id(1)).part_number == "CAD-2001"

    async def test_another_file_never_gets_a_former_number(self):
        other = _linked(2, part_number="CAD-1002", pdm_file_id=101)
        registry = FakePartNumberRegistry({"CAD-1001": "made", "CAD-1002": "made"})
        rig = Rig(made_items=[_linked(), other], registry=registry)
        await rig.use_case.execute(_numbered(2, "CAD-1010"))

        outcome = await rig.use_case.execute(_numbered(2, "CAD-1001", file_id=101))

        assert outcome.action == "conflict"
        assert (await rig.made_item_repo.get_by_id(2)).part_number == "CAD-1002"


async def test_blank_card_values_keep_the_date_and_note_of_the_release():
    release = PdmTransition(
        destination_state_id=RELEASED_STATE_ID,
        destination_state_name="Released",
        user_id=77,
        user_name="jdoe",
        occurred_at=datetime(2026, 11, 2, 12, tzinfo=UTC),
        comment="first release",
    )
    blank = {"Glados.RevisionDate": "", "Glados.RevisionNote": ""}
    rig = Rig(pdm_transitions=[release])
    created = await rig.use_case.execute(_made(3, **blank))

    await rig.use_case.execute(_made(4, **{**blank, "Glados.Material": "1.4301"}))

    item = await rig.made_item_repo.get_by_id(created.item_id)
    assert item.pdm_file_version == 4
    assert item.revision_date == date(2026, 11, 2)
    assert item.revision_note == "first release"


async def test_values_on_the_card_still_replace_date_and_note():
    item = _linked()
    item.revision_note = "old"
    rig = Rig(made_items=[item])

    await rig.use_case.execute(
        _made(2, **{"Glados.RevisionDate": "03.11.2026", "Glados.RevisionNote": "new"})
    )

    item = await rig.made_item_repo.get_by_id(1)
    assert (item.revision_date, item.revision_note) == (date(2026, 11, 3), "new")


class TestLinkOfASkippedFile:
    @pytest.mark.parametrize(
        "skipped",
        [
            _made(3, state_id=UNWATCHED_STATE_ID),
            _made(3, **{"PDM.Revision": ""}),
            _numbered(3, "no pattern"),
        ],
    )
    async def test_the_snapshot_stays_on_its_item(self, skipped):
        rig = Rig(made_items=[_linked()])
        await rig.use_case.execute(_made(2))

        outcome = await rig.use_case.execute(skipped)

        assert (outcome.action, outcome.item_id) == ("skipped", None)
        snapshot = await rig.snapshot_repo.get_by_file("V1", 100)
        assert snapshot.sync_state == "skipped"
        assert snapshot.item_id == 1

    async def test_a_file_of_the_other_kind_loses_the_link(self):
        rig = Rig(made_items=[_linked()])
        await rig.use_case.execute(_made(2))

        await rig.use_case.execute(
            make_payload(
                kind="bought",
                file_id=100,
                file_version=3,
                state_id=UNWATCHED_STATE_ID,
                variables=dict(BOUGHT_VARIABLES),
            )
        )

        assert (await rig.snapshot_repo.get_by_file("V1", 100)).item_id is None


class TestLabelsThatDoNotSort:
    """ "00" is longer than "A", so by its label it would stay the newest."""

    @staticmethod
    def _rig() -> Rig:
        first = _linked(1, revision="00")
        first.status = MadeItemCatalogueStatus.REPLACED
        return Rig(made_items=[first, _linked(2, revision="A", pdm_file_version=4)])

    async def test_a_further_check_in_updates_the_current_revision(self):
        rig = self._rig()

        outcome = await rig.use_case.execute(_made(5))

        assert outcome.action == "updated"
        assert outcome.item_id == 2

    async def test_an_obsolete_state_leaves_the_old_revision_alone(self):
        rig = self._rig()

        await rig.use_case.execute(_made(5, state_id=OBSOLETE_STATE_ID))

        assert (await rig.made_item_repo.get_by_id(1)).status == MadeItemCatalogueStatus.REPLACED
        assert (await rig.made_item_repo.get_by_id(2)).status == MadeItemCatalogueStatus.INACTIVE
