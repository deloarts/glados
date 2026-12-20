"""
Build the IStoragePort implementation for the provider the storage settings
name, with the connection from the env (cfg.storage). The settings row only
says which provider is active; where that provider lives is never stored in
the database. Raises StorageMigrationError when the provider is unknown or
its connection is not set.
"""

from __future__ import annotations

from src.modules.platform.adapters.outbound.external.storage.local_storage import (
    LocalStorageAdapter,
)
from src.modules.platform.adapters.outbound.external.storage.s3_storage import S3StorageAdapter
from src.modules.platform.domain.entities.admin_settings.storage import AdminStorageSettings
from src.modules.platform.domain.entities.admin_settings.storage import StorageConnection
from src.modules.platform.domain.exceptions import StorageMigrationError
from src.modules.platform.domain.value_objects.storage_provider import StorageProvider
from src.modules.platform.infrastructure.config.settings import StorageSettings
from src.modules.platform.infrastructure.config.settings import cfg
from src.modules.platform.ports.outbound.storage_port import IStoragePort


def create_storage_adapter(settings: AdminStorageSettings) -> IStoragePort:
    """Return the storage adapter for the provider the settings name."""
    return build_storage_adapter(settings.provider, cfg.storage)


def build_storage_adapter(provider: StorageProvider, connection: StorageSettings) -> IStoragePort:
    """Return the adapter for `provider`, reached through `connection`."""
    match provider:
        case StorageProvider.LOCAL:
            return LocalStorageAdapter(
                base_dir=connection.local_dir, require_mount=connection.local_require_mount
            )

        case StorageProvider.S3:
            if (
                not connection.endpoint_url
                or not connection.access_key
                or not connection.secret_key
            ):
                raise StorageMigrationError(
                    "The s3 provider needs STORAGE__ENDPOINT_URL, STORAGE__ACCESS_KEY and"
                    " STORAGE__SECRET_KEY in the env."
                )
            return S3StorageAdapter(
                bucket=connection.bucket_name,
                access_key=connection.access_key,
                secret_key=connection.secret_key,
                region=connection.region,
                endpoint_url=connection.endpoint_url,
            )

        case _:
            raise StorageMigrationError(f"Unknown storage provider: {provider!r}.")


def storage_connection(connection: StorageSettings | None = None) -> StorageConnection:
    """The env connection without the secret, for the admin area."""
    settings = connection or cfg.storage
    return StorageConnection(
        local_dir=settings.local_dir,
        endpoint_url=settings.endpoint_url,
        bucket=settings.bucket_name,
        region=settings.region,
        access_key=settings.access_key,
        secret_configured=bool(settings.secret_key),
    )
