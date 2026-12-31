"""
Race tests of the account writes. A user row is written whole, so a request
that read it before an administrator's change and writes it afterwards would
undo that change: a deactivated account would be active again, a taken
permission would be back. The use cases read the row again under its lock, and
the login writes only its own columns while the account is still as it was.
"""

from collections.abc import Awaitable
from collections.abc import Callable
from typing import Any

import pytest
from sqlalchemy import func
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine

from src.bootstrap.adapters.outbound.persistence.repositories.admin_settings_repository import (
    SqlAlchemyAdminSettingsRepository,
)
from src.modules.platform.adapters.inbound.api.deps import auth as auth_deps
from src.modules.platform.adapters.inbound.api.deps import users as user_deps
from src.modules.platform.adapters.inbound.api.deps.services import get_login_attempt_tracker
from src.modules.platform.adapters.outbound.persistence.models.user_model import UserOrmModel
from src.modules.platform.adapters.outbound.persistence.models.user_session_model import (
    UserSessionOrmModel,
)
from src.modules.platform.adapters.outbound.persistence.repositories.user_repository import (
    SqlAlchemyUserRepository,
)
from src.modules.platform.application.dto.login_dto import PasswordLoginCommand
from src.modules.platform.application.dto.login_dto import SessionIssued
from src.modules.platform.application.dto.user_dto import UpdateUserCommand
from src.modules.platform.domain.entities.admin_settings.maintenance import AdminMaintenanceSettings
from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.exceptions import InactiveUserError
from src.modules.platform.domain.value_objects.permission import Permission
from tests.factories import make_user
from tests.integration._terminal_helpers import seed_security
from tests.integration.fakes import FakeLoginAttemptTracker
from tests.pg._floor import Floor
from tests.pg._race import SIDE
from tests.pg._race import Gate
from tests.pg._race import outcomes
from tests.pg._race import sessions
from tests.pg._race import start
from tests.pg._race import wait_for_lock
from tests.pg._wiring import build
from tests.pg.conftest import RACE_A
from tests.pg.conftest import RACE_B


async def _request[R](
    side: str, engine: AsyncEngine, factory: Callable[..., Any], call: Callable[[Any], Awaitable[R]]
) -> R:
    SIDE.set(side)
    async with sessions(engine)() as db:
        use_case = await build(factory, db, {get_login_attempt_tracker: FakeLoginAttemptTracker()})
        try:
            return await call(use_case)
        except BaseException:
            await db.rollback()
            raise


async def _seed(floor: Floor) -> tuple[User, User]:
    """An administrator and a worker who may write orders."""
    await seed_security(floor.db)
    await SqlAlchemyAdminSettingsRepository(floor.db).save_maintenance(
        AdminMaintenanceSettings(id=1, enabled=False, message=None)
    )
    repo = SqlAlchemyUserRepository(floor.db)
    admin = await repo.save(
        make_user(id=0, username="boss", permissions=[Permission.WRITE_SETTINGS])
    )
    worker = await repo.save(
        make_user(id=0, username="worker", permissions=[Permission.WRITE_ORDERS])
    )
    await floor.db.commit()
    return admin, worker


async def _read(engine: AsyncEngine, user_id: int) -> tuple[UserOrmModel, int]:
    """The worker's row and the number of sessions."""
    async with sessions(engine)() as db:
        row = await db.get(UserOrmModel, user_id)
        assert row is not None
        live = await db.scalar(
            select(func.count())
            .select_from(UserSessionOrmModel)
            .where(UserSessionOrmModel.user_id == user_id, UserSessionOrmModel.revoked_at.is_(None))
        )
        return row, int(live or 0)


def _login(engine: AsyncEngine, side: str) -> Awaitable[Any]:
    cmd = PasswordLoginCommand(
        username="worker",
        password="pass1234",
        client_ip="10.0.0.7",
        user_agent="terminal",
        trusted_device_secret=None,
    )
    return _request(side, engine, auth_deps.get_password_login_use_case, lambda u: u.execute(cmd))


def _update(
    engine: AsyncEngine, side: str, actor: User, target: User, **fields: Any
) -> Awaitable[Any]:
    return _request(
        side,
        engine,
        user_deps.get_update_user_use_case,
        lambda u: u.execute(actor, target.id, UpdateUserCommand(**fields)),
    )


@pytest.fixture(autouse=True)
def _password_is_right(monkeypatch: pytest.MonkeyPatch) -> None:
    async def right(plain: str, hashed: str) -> bool:
        return True

    monkeypatch.setattr(auth_deps, "averify_hash", right)


async def test_a_deactivation_while_the_login_stamps_leaves_no_session(
    floor: Floor,
    engine_a: AsyncEngine,
    engine_b: AsyncEngine,
    watcher: AsyncEngine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The login holds the row when the administrator arrives. They wait for
    it, and then end the session it just made."""
    admin, worker = await _seed(floor)
    gate = Gate("a")
    monkeypatch.setattr(
        SqlAlchemyUserRepository,
        "stamp_login",
        gate.wrap(SqlAlchemyUserRepository.stamp_login, after=True),
    )
    login = start(_login(engine_a, "a"))
    await gate.wait_reached()
    deactivation = start(_update(engine_b, "b", admin, worker, is_active=False))
    await wait_for_lock(watcher, RACE_B)
    gate.release()

    signed_in, deactivated = await outcomes(login, deactivation)
    assert isinstance(signed_in, SessionIssued)
    assert not isinstance(deactivated, BaseException)
    row, live = await _read(watcher, worker.id)
    assert not row.is_active
    assert live == 0


async def test_a_login_that_waited_for_the_deactivation_is_refused(
    floor: Floor,
    engine_a: AsyncEngine,
    engine_b: AsyncEngine,
    watcher: AsyncEngine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    admin, worker = await _seed(floor)
    gate = Gate("b")
    monkeypatch.setattr(
        SqlAlchemyUserRepository,
        "get_for_update",
        gate.wrap(SqlAlchemyUserRepository.get_for_update, after=True),
    )
    deactivation = start(_update(engine_b, "b", admin, worker, is_active=False))
    await gate.wait_reached()
    login = start(_login(engine_a, "a"))
    await wait_for_lock(watcher, RACE_A)
    gate.release()

    refused, _ = await outcomes(login, deactivation)
    assert isinstance(refused, InactiveUserError)
    row, live = await _read(watcher, worker.id)
    assert not row.is_active
    assert row.last_logged_in is None
    assert live == 0


async def test_an_own_profile_save_does_not_bring_back_a_taken_permission(
    floor: Floor,
    engine_a: AsyncEngine,
    engine_b: AsyncEngine,
    watcher: AsyncEngine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    admin, worker = await _seed(floor)
    gate = Gate("b")
    monkeypatch.setattr(
        SqlAlchemyUserRepository,
        "get_for_update",
        gate.wrap(SqlAlchemyUserRepository.get_for_update, after=True),
    )
    taken = start(_update(engine_b, "b", admin, worker, permissions=[]))
    await gate.wait_reached()
    renamed = start(_update(engine_a, "a", worker, worker, full_name="New Name"))
    await wait_for_lock(watcher, RACE_A)
    gate.release()

    results = await outcomes(taken, renamed)
    assert [r for r in results if isinstance(r, BaseException)] == []
    row, _ = await _read(watcher, worker.id)
    assert (row.permissions, row.full_name) == ([], "New Name")


async def test_two_terminals_sign_in_to_one_account_at_the_same_time(
    floor: Floor, engine_a: AsyncEngine, engine_b: AsyncEngine, watcher: AsyncEngine
) -> None:
    """The shop floor shares one account, so neither sign-in may refuse the
    other."""
    _, worker = await _seed(floor)
    results = await outcomes(start(_login(engine_a, "a")), start(_login(engine_b, "b")))
    assert all(isinstance(r, SessionIssued) for r in results)
    assert (await _read(watcher, worker.id))[1] == 2


async def test_a_name_is_looked_up_as_the_unique_index_compares_it(floor: Floor) -> None:
    """Python lowers this capital I with a dot to two characters, Postgres to
    a plain i. Whatever the index refuses, the lookup finds, so the person
    reads that the name is taken."""
    repo = SqlAlchemyUserRepository(floor.db)
    saved = await repo.save(
        make_user(id=0, username="ibrahim", email="ibrahim@example.com", permissions=[])
    )
    await floor.db.commit()

    spelled = "\u0130brahim"
    assert await floor.db.scalar(select(func.lower(spelled))) == "ibrahim"
    by_name = await repo.get_by_username_ci(spelled)
    by_email = await repo.get_by_email_ci(f"{spelled}@example.com")
    by_login = await repo.get_by_username_or_email(f" {spelled} ")
    assert by_name is not None and by_name.id == saved.id
    assert by_email is not None and by_email.id == saved.id
    assert by_login is not None and by_login.id == saved.id
