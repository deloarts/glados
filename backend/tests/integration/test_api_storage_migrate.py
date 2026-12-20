"""
HTTP-level coverage for `POST /api/v1/web/admin/settings/storage/test`
(TestStorageConnection) and `POST /api/v1/web/admin/settings/storage/migrate`
(MigrateStorage).

The connection test checks the provider the settings name, reached through
the connection in the env. The `local` provider needs nothing but a
directory, so it is the only provider these tests exercise end to end; an
`s3` provider without an env connection is refused by create_storage_adapter
before any network call. Switching providers is frozen, so the migration
refuses every request after the permission check and changes nothing.
"""

from sqlalchemy import text

from src.bootstrap.adapters.outbound.persistence.repositories.admin_settings_repository import (
    SqlAlchemyAdminSettingsRepository,
)
from src.modules.platform.domain.entities.admin_settings.storage import AdminStorageSettings
from src.modules.platform.domain.value_objects.permission import Permission

TEST_URL = "/api/v1/web/admin/settings/storage/test"
MIGRATE_URL = "/api/v1/web/admin/settings/storage/migrate"


def _local_body(**overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "provider": "local",
        "enabled": True,
        "backup_enabled": False,
        "backup_path": None,
        "backup_cron": None,
        "backup_retention_count": 7,
    }
    body.update(overrides)
    return body


async def _enable_local_storage(db, tmp_path, monkeypatch, provider: str = "local") -> None:
    from src.modules.platform.infrastructure.config.settings import cfg

    media = tmp_path / "media"
    media.mkdir()
    monkeypatch.setattr(cfg.storage, "local_dir", str(media))

    await db.execute(text("DELETE FROM admin_storage_settings"))
    await db.commit()
    await SqlAlchemyAdminSettingsRepository(db).save_storage(
        AdminStorageSettings(
            id=1,
            provider=provider,
            enabled=True,
            backup_enabled=False,
            backup_path=None,
            backup_cron=None,
            backup_retention_count=7,
        )
    )
    await db.commit()


class TestConnectionPermission:
    async def test_requires_write_settings(self, auth_client):
        client = await auth_client(permissions=[])

        response = await client.post(TEST_URL)

        assert response.status_code == 403


class TestConnectionHappyPath:
    async def test_local_provider_succeeds(self, auth_client, db, tmp_path, monkeypatch):
        await _enable_local_storage(db, tmp_path, monkeypatch)
        client = await auth_client(permissions=[Permission.WRITE_SETTINGS])

        response = await client.post(TEST_URL)

        assert response.status_code == 204


class TestConnectionErrorMapping:
    async def test_s3_without_an_env_connection_maps_to_400(
        self, auth_client, db, tmp_path, monkeypatch
    ):
        """create_storage_adapter raises StorageMigrationError before any
        network call is attempted, so this needs no real S3 endpoint."""
        from src.modules.platform.infrastructure.config.settings import cfg

        await _enable_local_storage(db, tmp_path, monkeypatch, provider="s3")
        monkeypatch.setattr(cfg.storage, "endpoint_url", None)
        client = await auth_client(permissions=[Permission.WRITE_SETTINGS])

        response = await client.post(TEST_URL)

        assert response.status_code == 400
        assert response.json()["code"] == "StorageMigrationError"


class TestMigratePermission:
    async def test_requires_write_settings(self, auth_client):
        client = await auth_client(permissions=[])

        response = await client.post(MIGRATE_URL, json=_local_body())

        assert response.status_code == 403


class TestMigrateIsFrozen:
    async def test_the_migration_is_refused_and_changes_nothing(
        self, auth_client, db, tmp_path, monkeypatch
    ):
        await _enable_local_storage(db, tmp_path, monkeypatch)
        (tmp_path / "media" / "docket.pdf").write_bytes(b"fake-pdf-bytes")
        client = await auth_client(permissions=[Permission.WRITE_SETTINGS])

        response = await client.post(MIGRATE_URL, json=_local_body(backup_enabled=True))

        assert response.status_code == 409
        assert response.json()["code"] == "StorageSwitchFrozenError"
        assert (tmp_path / "media" / "docket.pdf").read_bytes() == b"fake-pdf-bytes"
        db.expire_all()
        stored = await SqlAlchemyAdminSettingsRepository(db).get_storage()
        assert (stored.provider, stored.backup_enabled) == ("local", False)

    async def test_a_migration_to_another_provider_is_refused(
        self, auth_client, db, tmp_path, monkeypatch
    ):
        await _enable_local_storage(db, tmp_path, monkeypatch)
        client = await auth_client(permissions=[Permission.WRITE_SETTINGS])

        response = await client.post(MIGRATE_URL, json=_local_body(provider="s3"))

        assert response.status_code == 409
        assert response.json()["code"] == "StorageSwitchFrozenError"
        db.expire_all()
        assert (await SqlAlchemyAdminSettingsRepository(db).get_storage()).provider == "local"
