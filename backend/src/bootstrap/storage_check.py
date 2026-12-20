"""
The startup check that the storage provider the database names can be reached
with the connection in the env. It runs after the migrations and the seed, so
the storage row exists and its provider value is current.

The S3 connection columns an earlier version wrote are read here directly
from the ORM row, because the domain entity no longer carries them.
"""

from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.platform.adapters.outbound.persistence.models.admin_settings_model.storage import (
    AdminStorageSettingsOrmModel,
)
from src.modules.platform.infrastructure.config.boot_guard import StoredStorageConnection
from src.modules.platform.infrastructure.config.boot_guard import assert_storage_matches_database
from src.modules.platform.infrastructure.config.settings import StorageSettings

_SINGLETON_ID = 1


async def check_storage_connection(db: AsyncSession, storage: StorageSettings) -> None:
    """Raise RuntimeError when the env cannot reach the provider the
    database names, see assert_storage_matches_database."""
    row = await db.get(AdminStorageSettingsOrmModel, _SINGLETON_ID)
    if row is None:
        return
    stored = StoredStorageConnection(
        endpoint_url=row.endpoint_url,
        bucket_name=row.bucket_name,
        access_key=row.access_key,
        secret_key=row.secret_key,
    )
    assert_storage_matches_database(storage, row.provider, stored)
