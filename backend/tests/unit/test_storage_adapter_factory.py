"""
create_storage_adapter builds the adapter for the provider the settings name,
with the connection from the env, and rejects an S3 connection that is only
partly set or a provider that no longer exists.
"""

from pathlib import Path

import pytest

from src.modules.platform.adapters.outbound.external.storage.factory import build_storage_adapter
from src.modules.platform.adapters.outbound.external.storage.factory import create_storage_adapter
from src.modules.platform.adapters.outbound.external.storage.factory import storage_connection
from src.modules.platform.adapters.outbound.external.storage.local_storage import (
    LocalStorageAdapter,
)
from src.modules.platform.adapters.outbound.external.storage.s3_storage import S3StorageAdapter
from src.modules.platform.domain.entities.admin_settings.storage import AdminStorageSettings
from src.modules.platform.domain.exceptions import StorageMigrationError
from src.modules.platform.infrastructure.config.settings import StorageSettings
from src.modules.platform.infrastructure.config.settings import cfg


def _settings(provider: str) -> AdminStorageSettings:
    return AdminStorageSettings(
        id=1,
        provider=provider,
        enabled=True,
        backup_enabled=False,
        backup_path=None,
        backup_cron=None,
        backup_retention_count=7,
    )


def _s3(**overrides: object) -> StorageSettings:
    values: dict[str, object] = dict(
        provider="s3",
        endpoint_url="http://seaweedfs:8333",
        access_key="glados",
        secret_key="a-secret-of-enough-length",
    )
    values.update(overrides)
    return StorageSettings(**values)  # type: ignore[arg-type]


def test_the_local_provider_uses_the_env_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cfg.storage, "local_dir", str(tmp_path))

    adapter = create_storage_adapter(_settings("local"))

    assert isinstance(adapter, LocalStorageAdapter)


def test_the_s3_provider_builds_the_s3_adapter() -> None:
    assert isinstance(build_storage_adapter("s3", _s3()), S3StorageAdapter)


@pytest.mark.parametrize("missing", ["endpoint_url", "access_key", "secret_key"])
def test_s3_without_a_complete_connection_is_rejected(missing: str) -> None:
    with pytest.raises(StorageMigrationError, match="STORAGE__ENDPOINT_URL"):
        build_storage_adapter("s3", _s3(**{missing: None}))


@pytest.mark.parametrize("provider", ["seaweedfs", "azure"])
def test_a_retired_provider_is_rejected(provider: str) -> None:
    with pytest.raises(StorageMigrationError, match="Unknown storage provider"):
        build_storage_adapter(provider, _s3())


def test_the_connection_for_the_admin_area_never_carries_the_secret() -> None:
    connection = storage_connection(_s3(bucket_name="files", region="eu-central-1"))

    assert connection.endpoint_url == "http://seaweedfs:8333"
    assert connection.bucket == "files"
    assert connection.region == "eu-central-1"
    assert connection.access_key == "glados"
    assert connection.secret_configured is True
    assert "a-secret-of-enough-length" not in repr(connection)
