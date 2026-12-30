"""
What an account keeps and loses when somebody shuts it out, over HTTP and a
real database: deactivation, reactivation, an administrator's password reset
and a forced logout. Also the login that is under way at that moment, and the
partial user updates, which must write only what they were sent.
"""

from typing import Any
from uuid import uuid4

import pytest
from sqlalchemy import func
from sqlalchemy import select
from sqlalchemy import update

from src.modules.platform.adapters.inbound.api.deps import auth as auth_deps
from src.modules.platform.adapters.outbound.persistence.models.user_model import UserOrmModel
from src.modules.platform.adapters.outbound.persistence.models.user_passkey_model import (
    UserPasskeyOrmModel,
)
from src.modules.platform.adapters.outbound.persistence.models.user_session_model import (
    UserSessionOrmModel,
)
from src.modules.platform.adapters.outbound.persistence.repositories.passkey_repository import (
    SqlAlchemyPasskeyRepository,
)
from src.modules.platform.adapters.outbound.persistence.repositories.user_repository import (
    SqlAlchemyUserRepository,
)
from src.modules.platform.adapters.outbound.persistence.session import SessionLocal
from src.modules.platform.domain.entities.passkey import make_passkey
from src.modules.platform.domain.value_objects.permission import Permission
from tests.integration.conftest import _new_client
from tests.integration.conftest import auth_headers
from tests.integration.test_api_web_login import login
from tests.integration.test_api_web_login import relaxed_security  # noqa: F401

USERS = "/api/v1/web/users"
ME = f"{USERS}/me"


@pytest.fixture
async def admin(auth_client):
    return await auth_client(
        username="boss", email="boss@example.com", permissions=[Permission.WRITE_SETTINGS]
    )


async def _set(user_id: int, **values: Any) -> None:
    async with SessionLocal() as other:
        await other.execute(update(UserOrmModel).where(UserOrmModel.id == user_id).values(**values))
        await other.commit()


async def _row(user_id: int) -> UserOrmModel:
    async with SessionLocal() as fresh:
        row = await fresh.get(UserOrmModel, user_id)
        assert row is not None
        return row


async def _count(model: Any, user_id: int) -> int:
    async with SessionLocal() as fresh:
        return await fresh.scalar(
            select(func.count()).select_from(model).where(model.user_id == user_id)
        )


async def _add_passkey(user_id: int) -> None:
    async with SessionLocal() as other:
        await SqlAlchemyPasskeyRepository(other).save(
            make_passkey(
                user_id=user_id,
                credential_id=uuid4().bytes,
                public_key=b"key",
                sign_count=0,
                name="Phone",
                transports=[],
                backed_up=False,
            )
        )
        await other.commit()


class TestReactivation:
    @pytest.mark.parametrize("since_before_the_upgrade", [False, True])
    async def test_an_old_session_does_not_come_back(
        self, admin, create_user, since_before_the_upgrade
    ):
        """Older versions deactivated an account and left its sessions as they
        were, so the second case plants only the flag."""
        user = await create_user()
        await _add_passkey(user.id)
        async with _new_client() as old:
            old.headers.update(await auth_headers(user))
            assert (await old.get(ME)).status_code == 200

            if since_before_the_upgrade:
                await _set(user.id, is_active=False)
            else:
                assert (await admin.delete(f"{USERS}/{user.id}")).status_code == 200
            assert (await old.get(ME)).status_code in (401, 403)

            response = await admin.put(f"{USERS}/{user.id}", json={"is_active": True})
            assert response.status_code == 200, response.text
            assert (await old.get(ME)).status_code == 401
        assert await _count(UserPasskeyOrmModel, user.id) == 1


class TestPasskeysAndForcedLogout:
    async def test_an_administrators_routes_remove_them_and_the_own_logout_does_not(
        self, admin, create_user
    ):
        user = await create_user()
        await _add_passkey(user.id)
        async with _new_client() as own:
            own.headers.update(await auth_headers(user))
            assert (await own.delete(f"{ME}/session")).status_code == 200
        assert await _count(UserPasskeyOrmModel, user.id) == 1

        assert (await admin.delete(f"{USERS}/{user.id}/session")).status_code == 200
        assert await _count(UserPasskeyOrmModel, user.id) == 0

        await _add_passkey(user.id)
        boss = (await admin.get(ME)).json()["id"]
        await _add_passkey(boss)
        response = await admin.delete(f"{USERS}/sessions")
        assert response.json() == {"count": 1}
        assert await _count(UserPasskeyOrmModel, user.id) == 0
        assert await _count(UserPasskeyOrmModel, boss) == 1
        assert (await admin.get(ME)).status_code == 200


class TestSharedAccount:
    async def test_it_can_still_be_saved_after_a_member_was_deactivated(self, admin, create_user):
        worker = await create_user(username="worker", email="worker@example.com")
        colleague = await create_user(username="colleague", email="colleague@example.com")
        floor = await create_user(username="floor", email="floor@example.com")
        response = await admin.put(
            f"{USERS}/{floor.id}",
            json={"is_shared_account": True, "member_ids": [worker.id, colleague.id]},
        )
        assert response.status_code == 200, response.text

        assert (await admin.delete(f"{USERS}/{worker.id}")).status_code == 200

        async with _new_client() as terminal:
            terminal.headers.update(await auth_headers(floor))
            response = await terminal.put(f"{ME}/theme", json={"theme_dark_mode": False})
            assert response.status_code == 200, response.text
            assert response.json()["member_ids"] == [colleague.id]


class TestLoginUnderWay:
    """The password check takes long enough for an administrator to act. The
    check is replaced by one that lets them act in another session."""

    def _during_the_check(self, monkeypatch, user_id: int, **values: Any) -> None:
        async def slow_check(plain: str, hashed: str) -> bool:
            await _set(user_id, **values)
            return True

        monkeypatch.setattr(auth_deps, "averify_hash", slow_check)

    @pytest.mark.parametrize(
        "change", [{"is_active": False}, {"hashed_password": "reset"}, {"token_version": 5}]
    )
    async def test_it_is_refused_and_undoes_nothing(
        self,
        client,
        create_user,
        monkeypatch,
        relaxed_security,  # noqa: F811
        change,
    ):
        user = await create_user()
        self._during_the_check(monkeypatch, user.id, **change)

        assert (await login(client)).status_code in (401, 403)
        row = await _row(user.id)
        assert {name: getattr(row, name) for name in change} == change
        assert row.last_logged_in is None
        assert await _count(UserSessionOrmModel, user.id) == 0

    async def test_a_change_that_does_not_end_the_login_is_kept(
        self,
        client,
        create_user,
        monkeypatch,
        relaxed_security,  # noqa: F811
    ):
        """The login used to write the whole row back as it had read it."""
        user = await create_user(permissions=[Permission.WRITE_ORDERS])
        self._during_the_check(monkeypatch, user.id, permissions=[], full_name="Renamed")

        assert (await login(client)).status_code == 200
        row = await _row(user.id)
        assert (row.permissions, row.full_name) == ([], "Renamed")
        assert row.last_logged_in is not None


class TestPartialUpdates:
    async def test_one_theme_field_leaves_the_others(self, auth_client):
        client = await auth_client()
        before = (await client.get(ME)).json()
        response = await client.put(
            f"{ME}/theme", json={"theme_dark_mode": not before["theme_dark_mode"]}
        )
        assert response.status_code == 200, response.text
        assert response.json() == {**before, "theme_dark_mode": not before["theme_dark_mode"]}

    async def test_a_null_changes_nothing_but_the_rfid_tag(self, admin, create_user):
        user = await create_user()
        url = f"{USERS}/{user.id}"
        assert (await admin.put(url, json={"rfid": "04A1B2C3D4"})).json()["rfid_configured"]
        before = (await admin.get(url)).json()

        nulls = {"username": None, "is_active": None, "date_format": None, "permissions": None}
        response = await admin.put(url, json=nulls)
        assert response.status_code == 200, response.text
        assert response.json() == before

        response = await admin.put(url, json={"rfid": None})
        assert response.json() == {**before, "rfid_configured": False}


async def test_members_are_removed_from_every_shared_account(db, create_user) -> None:
    repo = SqlAlchemyUserRepository(db)
    worker = await create_user(username="worker", email="worker@example.com")
    floors = []
    for n in (1, 2):
        floor = await create_user(username=f"floor{n}", email=f"floor{n}@example.com")
        floor.is_shared_account, floor.member_ids = True, [worker.id]
        floors.append(await repo.save(floor))
    assert await repo.remove_member_everywhere(worker.id) == [f.id for f in floors]
    await db.commit()
    for floor in floors:
        fresh = await repo.get_by_id_fresh(floor.id)
        assert fresh is not None
        assert fresh.member_ids == []
