"""
HTTP-level coverage for `POST /api/v1/web/admin/settings/storage/migrate/stream`
and `GET /api/v1/web/admin/settings/storage/migrate/status`.

Switching providers is frozen, so the stream refuses every request after the
permission check, before a stream opens or the app-wide mutex is taken. The
status route still reports a run from the registry. Redis is swapped for the
run registry's in-memory fake, as in test_api_auto_plan_stream.py.
"""

import pytest

from src.bootstrap.adapters.outbound.persistence.repositories.admin_settings_repository import (
    SqlAlchemyAdminSettingsRepository,
)
from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.value_objects.permission import Permission
from src.modules.platform.infrastructure import storage_migration_run_registry as registry
from src.modules.platform.infrastructure.run_registry import update_snapshot
from tests.integration.test_api_storage_migrate import _enable_local_storage
from tests.integration.test_api_storage_migrate import _local_body
from tests.unit.test_autoplan_run_registry import FakeRedis

BASE = "/api/v1/web/admin/settings/storage/migrate"
STREAM = f"{BASE}/stream"
STATUS = f"{BASE}/status"


@pytest.fixture
def fake_redis(monkeypatch) -> FakeRedis:
    fake = FakeRedis()
    monkeypatch.setattr(registry, "get_async_redis_client", lambda: fake)
    return fake


@pytest.fixture
async def owner(create_user) -> User:
    return await create_user(username="migration-owner", email="migration-owner@example.com")


async def test_storage_migrate_stream_requires_write_settings(fake_redis, auth_client) -> None:
    client = await auth_client(permissions=[Permission.READ_SETTINGS])

    resp = await client.post(STREAM, json=_local_body())

    assert resp.status_code == 403
    assert not resp.headers.get("content-type", "").startswith("text/event-stream")
    assert await registry.read() is None


async def test_storage_migrate_stream_is_refused_before_a_stream_opens(
    fake_redis, auth_client, db, tmp_path, monkeypatch
) -> None:
    await _enable_local_storage(db, tmp_path, monkeypatch)
    client = await auth_client(permissions=[Permission.WRITE_SETTINGS])

    resp = await client.post(STREAM, json=_local_body(provider="s3", disk_warning_percent=50))

    assert resp.status_code == 409
    assert resp.json()["code"] == "StorageSwitchFrozenError"
    assert not resp.headers.get("content-type", "").startswith("text/event-stream")
    assert await registry.read() is None
    db.expire_all()
    stored = await SqlAlchemyAdminSettingsRepository(db).get_storage()
    assert (stored.provider, stored.disk_warning_percent) == ("local", 90)


async def test_storage_migration_status_reports_the_running_migration(
    fake_redis, auth_client, owner: User
) -> None:
    handle = await registry.try_acquire(user_id=owner.id, user_name=owner.full_name)
    assert handle is not None
    update_snapshot(handle, "copying", 12, 458, "documents/42/preview.png")
    await registry.heartbeat_once(handle)
    client = await auth_client(permissions=[Permission.READ_SETTINGS])

    body = (await client.get(STATUS)).json()

    assert body["running"] is True
    assert body["run"]["user_name"] == owner.full_name
    assert body["run"]["current"] == 12
    assert body["run"]["total"] == 458
    assert body["run"]["detail"] == "documents/42/preview.png"


async def test_storage_migration_status_requires_read_settings(fake_redis, auth_client) -> None:
    client = await auth_client(permissions=[])

    resp = await client.get(STATUS)

    assert resp.status_code == 403
