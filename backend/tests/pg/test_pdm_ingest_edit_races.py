"""
A person saves an edit of an item on a real Postgres while PDM marks the
item's file obsolete. The edit is kept, its changelog line included, and the
status is PDM's.

In the first test the edit is saved while the ingest asks PDM who changed
the state, after the ingest read the row. In the second the edit holds the
row at its commit, and the ingest's write waits for it and reads the row
again. An ingest that saved the row it read first would write the old note
in the one case and the old changelog in both.
"""

from collections.abc import Awaitable
from collections.abc import Callable
from collections.abc import Iterator
from datetime import UTC
from datetime import datetime
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine
from sqlalchemy.ext.asyncio import AsyncSession

from src.bootstrap.adapters.outbound.persistence.init_db import InitDatabase
from src.bootstrap.adapters.outbound.persistence.repositories.admin_settings_repository import (
    SqlAlchemyAdminSettingsRepository,
)
from src.bootstrap.workers.pdm_schedule import build_ingest_pdm_file
from src.modules.catalogue.adapters.outbound.persistence.models.supplier_model import (
    SupplierOrmModel,
)
from src.modules.catalogue.adapters.outbound.persistence.repositories.bought_item_repository.item import (
    SqlAlchemyBoughtItemRepository,
)
from src.modules.catalogue.adapters.outbound.persistence.repositories.made_item_repository.item import (
    SqlAlchemyMadeItemRepository,
)
from src.modules.external_data.application.dto.pdm_dto import IngestOutcome
from src.modules.external_data.application.services.pdm_session import PdmSessionService
from src.modules.platform.adapters.outbound.persistence.repositories.user_repository import (
    SqlAlchemyUserRepository,
)
from src.modules.platform.adapters.outbound.persistence.unit_of_work import SqlAlchemyUnitOfWork
from src.modules.platform.const import SYSTEM_USER
from src.modules.quality.adapters.outbound.persistence.repositories.print_template_repository import (
    SqlAlchemyPrintTemplateRepository,
)
from src.shared_kernel.domain.services.changelog_service import append_changelog
from tests.pg._race import SIDE
from tests.pg._race import Gate
from tests.pg._race import outcomes
from tests.pg._race import sessions
from tests.pg._race import start
from tests.pg._race import wait_for_lock
from tests.pg.conftest import RACE_A
from tests.pg.conftest import RACE_B
from tests.unit.ingest_pdm_file._helpers import BOUGHT_VARIABLES
from tests.unit.ingest_pdm_file._helpers import MADE_VARIABLES
from tests.unit.ingest_pdm_file._helpers import OBSOLETE_STATE_ID
from tests.unit.ingest_pdm_file._helpers import RELEASED_STATE_ID
from tests.unit.ingest_pdm_file._helpers import make_made_item_settings
from tests.unit.ingest_pdm_file._helpers import make_order_settings
from tests.unit.ingest_pdm_file._helpers import make_payload
from tests.unit.ingest_pdm_file._helpers import make_pdm_settings
from tests.unit.ingest_pdm_file.fakes import FakeAdminSettingsRepository
from tests.unit.ingest_pdm_file.fakes import FakePdmGateway

_MEANWHILE = "bend before welding"


@pytest.fixture
async def seeded(engine_a: AsyncEngine) -> None:
    """The seed every deployment starts from (settings rows, the system
    user ingest writes as), with PDM switched on, both kinds of item numbered
    from PDM and the manufacturer the bought card names."""
    async with sessions(engine_a)() as db:
        settings = SqlAlchemyAdminSettingsRepository(db)
        await InitDatabase(
            user_repo=SqlAlchemyUserRepository(db),
            admin_settings_repo=settings,
            print_template_repo=SqlAlchemyPrintTemplateRepository(db),
            db=db,
        ).run()
        await settings.save_pdm(make_pdm_settings())
        await settings.save_made_items(make_made_item_settings())
        await settings.save_orders(make_order_settings())
        system_user = await SqlAlchemyUserRepository(db).get_by_username(SYSTEM_USER)
        assert system_user is not None
        db.add(
            SupplierOrmModel(
                id=1,
                name="Acme",
                level="B",
                creator_id=system_user.id,
                created=datetime.now(UTC),
                changed=datetime.now(UTC),
                changes=[],
            )
        )
        await db.commit()


@pytest.fixture
def gate(monkeypatch: pytest.MonkeyPatch) -> Iterator[Gate]:
    """Stops the edit at its commit, with its row written and locked."""
    gate = Gate(RACE_A)
    monkeypatch.setattr(SqlAlchemyUnitOfWork, "commit", gate.wrap(SqlAlchemyUnitOfWork.commit))
    yield gate
    gate.release()


def _pdm_session(meanwhile: Callable[[], Awaitable[None]] | None) -> PdmSessionService:
    """PDM itself is never reached: the gateway runs `meanwhile` and answers
    the releaser lookup with no transitions, and the session keeps its token
    in memory."""
    gateway = FakePdmGateway()
    gateway.meanwhile = meanwhile
    return PdmSessionService(
        repo=FakeAdminSettingsRepository(pdm=make_pdm_settings()),
        gateway_factory=lambda connection: gateway,
    )


async def _ingest(
    engine: AsyncEngine,
    kind: str,
    version: int,
    state_id: int,
    meanwhile: Callable[[], Awaitable[None]] | None = None,
) -> IngestOutcome:
    SIDE.set(RACE_B)
    variables = dict(MADE_VARIABLES if kind == "made" else BOUGHT_VARIABLES)
    async with sessions(engine)() as db:
        ingest = build_ingest_pdm_file(db, _pdm_session(meanwhile))
        payload = make_payload(
            kind=kind, file_version=version, state_id=state_id, variables=variables
        )
        try:
            return await ingest.execute(payload)
        except BaseException:
            await db.rollback()
            raise


def _repository(db: AsyncSession, kind: str) -> Any:
    if kind == "made":
        return SqlAlchemyMadeItemRepository(db)
    return SqlAlchemyBoughtItemRepository(db)


async def _edit(engine: AsyncEngine, kind: str, item_id: int) -> None:
    """Saves a note as the update use cases do: lock, read, write, commit."""
    SIDE.set(RACE_A)
    async with sessions(engine)() as db:
        repo = _repository(db, kind)
        await repo.lock_for_update(item_id)
        item = await repo.get_by_id(item_id)
        item.note = _MEANWHILE
        item.changes = append_changelog(item.changes, "Planner", _MEANWHILE)
        await repo.save(item)
        await SqlAlchemyUnitOfWork(db).commit()


async def _assert_edit_kept_and_retired(engine: AsyncEngine, kind: str, item_id: int) -> None:
    async with sessions(engine)() as db:
        stored = await _repository(db, kind).get_by_id(item_id)
    assert stored.note == _MEANWHILE
    assert any(_MEANWHILE in str(line) for line in stored.changes)
    assert any("obsolete" in str(line) for line in stored.changes)
    assert stored.status == "inactive"
    assert stored.pdm_file_version == 2


@pytest.mark.parametrize("kind", ["made", "bought"])
async def test_an_edit_saved_while_pdm_is_asked_is_kept(
    seeded: None, engine_a: AsyncEngine, engine_b: AsyncEngine, kind: str
) -> None:
    created = await _ingest(engine_b, kind, 1, RELEASED_STATE_ID)
    assert created.item_id is not None
    item_id = created.item_id

    outcome = await _ingest(
        engine_b, kind, 2, OBSOLETE_STATE_ID, lambda: _edit(engine_a, kind, item_id)
    )

    assert outcome.action == "status"
    await _assert_edit_kept_and_retired(engine_a, kind, item_id)


@pytest.mark.parametrize("kind", ["made", "bought"])
async def test_an_edit_that_holds_the_row_is_waited_for_and_kept(
    seeded: None,
    gate: Gate,
    engine_a: AsyncEngine,
    engine_b: AsyncEngine,
    watcher: AsyncEngine,
    kind: str,
) -> None:
    created = await _ingest(engine_b, kind, 1, RELEASED_STATE_ID)
    assert created.action == "created"
    assert created.item_id is not None

    edit = start(_edit(engine_a, kind, created.item_id))
    retired = None
    try:
        await gate.wait_reached()
        retired = start(_ingest(engine_b, kind, 2, OBSOLETE_STATE_ID))
        await wait_for_lock(watcher, RACE_B)
    finally:
        gate.release()
    edited, outcome = await outcomes(edit, retired)

    assert edited is None
    assert isinstance(outcome, IngestOutcome)
    assert outcome.action == "status"
    await _assert_edit_kept_and_retired(engine_a, kind, created.item_id)
