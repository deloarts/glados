"""
The storage connection from the env against a real (SQLite) database: the
provider seed of a new database, the startup check that compares the env
with the connection an earlier version saved in the storage row (secret
decrypted through the ORM), and the GET and PUT storage routes, which show
the connection read-only and refuse a provider change.
"""

import pytest
from sqlalchemy import delete
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.bootstrap.adapters.outbound.persistence.init_db import InitDatabase
from src.bootstrap.adapters.outbound.persistence.repositories.admin_settings_repository import (
    SqlAlchemyAdminSettingsRepository,
)
from src.bootstrap.storage_check import check_storage_connection
from src.modules.platform.adapters.outbound.persistence.models.admin_settings_model.storage import (
    AdminStorageSettingsOrmModel,
)
from src.modules.platform.domain.value_objects.permission import Permission
from src.modules.platform.infrastructure.config.settings import StorageSettings
from src.modules.platform.infrastructure.config.settings import cfg

BASE = "/api/v1/web/admin/settings/storage"

_ENDPOINT = "http://seaweedfs:8333"
_SECRET = "a-storage-secret-of-enough-length"


def _env(**overrides: object) -> StorageSettings:
    values: dict[str, object] = dict(
        provider="s3",
        endpoint_url=_ENDPOINT,
        bucket_name="objects",
        access_key="glados",
        secret_key=_SECRET,
    )
    values.update(overrides)
    return StorageSettings(**values)  # type: ignore[arg-type]


async def _storage_row(db: AsyncSession, provider: str) -> None:
    """Replace the storage row."""
    await db.execute(delete(AdminStorageSettingsOrmModel))
    db.add(AdminStorageSettingsOrmModel(id=1, provider=provider, enabled=True))
    await db.commit()


class TestProviderSeed:
    async def _seed(self, db: AsyncSession) -> None:
        await InitDatabase(
            user_repo=None,  # type: ignore[arg-type]
            admin_settings_repo=SqlAlchemyAdminSettingsRepository(db),
            print_template_repo=None,  # type: ignore[arg-type]
            db=db,
        )._ensure_admin_settings()

    async def _stored_provider(self, db: AsyncSession) -> str:
        row = await db.scalar(
            select(AdminStorageSettingsOrmModel)
            .filter_by(id=1)
            .execution_options(populate_existing=True)
        )
        assert row is not None
        return row.provider

    async def test_a_new_database_takes_the_provider_from_the_env(self, db, monkeypatch):
        monkeypatch.setattr(cfg.storage, "provider", "s3")
        await db.execute(delete(AdminStorageSettingsOrmModel))
        await db.commit()

        await self._seed(db)

        assert await self._stored_provider(db) == "s3"

    async def test_an_existing_database_keeps_its_provider(self, db, monkeypatch):
        monkeypatch.setattr(cfg.storage, "provider", "s3")
        await _storage_row(db, "local")

        await self._seed(db)

        assert await self._stored_provider(db) == "local"


class TestStartupCheck:
    async def test_a_local_provider_needs_no_s3_connection(self, db):
        await _storage_row(db, "local")

        await check_storage_connection(db, StorageSettings())

    async def test_s3_with_an_env_connection_passes(self, db):
        await _storage_row(db, "s3")

        await check_storage_connection(db, _env())

    async def test_s3_without_an_env_connection_is_refused(self, db):
        await _storage_row(db, "s3")

        with pytest.raises(RuntimeError, match="no S3 connection"):
            await check_storage_connection(db, StorageSettings())

    async def test_a_retired_provider_is_refused(self, db):
        await _storage_row(db, "azure")

        with pytest.raises(RuntimeError, match="no longer supported"):
            await check_storage_connection(db, _env())

    async def test_a_database_without_a_storage_row_passes(self, db):
        await db.execute(delete(AdminStorageSettingsOrmModel))
        await db.commit()

        await check_storage_connection(db, StorageSettings())


class TestStorageRoutes:
    @pytest.fixture
    async def admin(self, auth_client):
        return await auth_client(permissions=[Permission.READ_SETTINGS, Permission.WRITE_SETTINGS])

    async def test_get_shows_the_env_connection_without_the_secret(self, admin, db, monkeypatch):
        await _storage_row(db, "s3")
        monkeypatch.setattr(cfg, "storage", _env(bucket_name="objects"))

        response = await admin.get(BASE)

        assert response.status_code == 200, response.text
        body = response.json()
        assert body["provider"] == "s3"
        assert body["connection"] == {
            "local_dir": "./media",
            "endpoint_url": _ENDPOINT,
            "bucket": "objects",
            "region": "us-east-1",
            "access_key": "glados",
            "secret_configured": True,
        }
        assert _SECRET not in response.text

    async def test_put_refuses_a_provider_change(self, admin, db):
        await _storage_row(db, "local")

        response = await admin.put(BASE, json={"provider": "s3", "enabled": True})

        assert response.status_code == 409, response.text
        assert response.json()["code"] == "StorageSwitchFrozenError"
        db.expire_all()
        assert (await SqlAlchemyAdminSettingsRepository(db).get_storage()).provider == "local"

    @pytest.mark.parametrize("provider", ["dropbox", "azure", "seaweedfs"])
    async def test_put_rejects_an_unknown_provider_at_the_schema(self, admin, db, provider):
        await _storage_row(db, "local")

        response = await admin.put(BASE, json={"provider": provider, "enabled": True})

        assert response.status_code == 422, response.text
