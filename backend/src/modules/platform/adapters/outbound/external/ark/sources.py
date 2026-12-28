"""
The `ISourceProvider` port: the database, plus the store the storage settings
name, with its connection from the env. Ark reads the bucket with the app's
own key pair.
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.ext.asyncio import async_sessionmaker

from src.modules.platform.adapters.outbound.persistence.models.admin_settings_model.storage import (
    AdminStorageSettingsOrmModel,
)
from src.modules.platform.domain.entities.backup_sources import Source
from src.modules.platform.domain.value_objects.storage_provider import StorageProvider
from src.modules.platform.infrastructure.config.settings import StorageSettings
from src.modules.platform.infrastructure.logging.logger import log

# Where docker-compose.yml mounts the files volume into Ark, read-only.
ARK_LOCAL_PATH = "/sources/local"


class ArkSourceProvider:
    """Storage that is switched off is still listed, because the database
    keeps naming the files in it. The container entrypoint sends the list of a
    new database before the backend has seeded its settings, so without a
    stored provider the env names it, as it does for the seed."""

    def __init__(
        self, sessions: async_sessionmaker[AsyncSession], storage: StorageSettings
    ) -> None:
        self._sessions = sessions
        self._storage = storage

    async def sources(self) -> list[Source]:
        async with self._sessions() as db:
            stored = await db.scalar(select(AdminStorageSettingsOrmModel.provider).limit(1))
        provider = stored or self._storage.provider
        sources = [Source("db", "database")]
        if provider == StorageProvider.LOCAL:
            sources.append(Source("local", "dir", {"path": ARK_LOCAL_PATH, "immutable": True}))
        elif self._storage.s3_configured:
            sources.append(
                Source(
                    "s3",
                    "s3",
                    {
                        "endpoint": self._storage.endpoint_url,
                        "bucket": self._storage.bucket_name,
                        "prefix": "",
                        "region": self._storage.region,
                        "path_style": True,
                        "access_key_id": self._storage.access_key,
                        "secret_access_key": self._storage.secret_key,
                        "immutable": True,
                    },
                )
            )
        else:
            log.error("The files are in S3, but the env has no connection; Ark cannot read them.")
        return sources
