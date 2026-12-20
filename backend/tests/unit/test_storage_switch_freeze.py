"""
The freeze on storage switches and the storage settings that remain
editable: UpdateStorageSettings keeps the provider and saves the rest, the
old migration refuses to run, the connection test uses the active provider,
and the response carries the env connection without the secret.
"""

import pytest
from pydantic import ValidationError

from src.modules.platform.application.dto.admin_settings_dto.storage import (
    UpdateStorageSettingsCommand,
)
from src.modules.platform.application.use_cases.admin_settings.get_storage_settings import (
    GetStorageSettings,
)
from src.modules.platform.application.use_cases.admin_settings.migrate_storage import MigrateStorage
from src.modules.platform.application.use_cases.admin_settings.test_storage_connection import (
    TestStorageConnection as CheckStorageConnection,
)
from src.modules.platform.application.use_cases.admin_settings.update_storage_settings import (
    UpdateStorageSettings,
)
from src.modules.platform.domain.entities.admin_settings.audit import AdminSettingsAuditEntry
from src.modules.platform.domain.entities.admin_settings.storage import AdminStorageSettings
from src.modules.platform.domain.entities.admin_settings.storage import StorageConnection
from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.exceptions import InsufficientPermissionsError
from src.modules.platform.domain.exceptions import StorageConnectionError
from src.modules.platform.domain.exceptions import StorageSwitchFrozenError
from src.modules.platform.domain.value_objects.permission import Permission
from src.modules.platform.ports.outbound.storage_port import IStoragePort
from tests.factories import make_user
from tests.unit.fakes import FakeUnitOfWork

_CONNECTION = StorageConnection(
    local_dir="/app/media",
    endpoint_url="http://seaweedfs:8333",
    bucket="objects",
    region="us-east-1",
    access_key="glados",
    secret_configured=True,
)


class _StorageRepo:
    """Only the storage part of IPlatformSettingsRepository."""

    def __init__(self, provider: str = "s3") -> None:
        self.storage = AdminStorageSettings(
            id=1,
            provider=provider,
            enabled=True,
            backup_enabled=False,
            backup_path=None,
            backup_cron=None,
            backup_retention_count=7,
        )
        self.audit: list[AdminSettingsAuditEntry] = []

    async def get_storage(self) -> AdminStorageSettings:
        return self.storage

    async def save_storage(self, settings: AdminStorageSettings) -> AdminStorageSettings:
        self.storage = settings
        return settings

    async def append_audit(self, entry: AdminSettingsAuditEntry) -> None:
        self.audit.append(entry)


class _Adapter:
    def __init__(self, error: Exception | None = None) -> None:
        self._error = error

    async def test_connection(self) -> None:
        if self._error is not None:
            raise self._error


def writer() -> User:
    return make_user(permissions=[Permission.WRITE_SETTINGS, Permission.READ_SETTINGS])


def command(**overrides: object) -> UpdateStorageSettingsCommand:
    values: dict[str, object] = {"provider": "s3", "enabled": True}
    values.update(overrides)
    return UpdateStorageSettingsCommand.model_validate(values)


class TestUpdateStorageSettings:
    async def test_saves_the_editable_fields_and_keeps_the_provider(self) -> None:
        repo = _StorageRepo()
        uow = FakeUnitOfWork()
        use_case = UpdateStorageSettings(repo, _CONNECTION, uow=uow)  # type: ignore[arg-type]

        result = await use_case.execute(
            writer(), command(enabled=False, backup_retention_count=3, disk_warning_percent=80)
        )

        assert repo.storage.provider == "s3"
        assert repo.storage.enabled is False
        assert repo.storage.backup_retention_count == 3
        assert repo.storage.disk_warning_percent == 80
        assert uow.committed
        assert len(repo.audit) == 1
        assert result.connection.bucket == "objects"
        assert result.connection.secret_configured is True

    async def test_refuses_a_provider_change(self) -> None:
        repo = _StorageRepo(provider="local")
        uow = FakeUnitOfWork()
        use_case = UpdateStorageSettings(repo, _CONNECTION, uow=uow)  # type: ignore[arg-type]

        with pytest.raises(StorageSwitchFrozenError):
            await use_case.execute(writer(), command(provider="s3"))

        assert repo.storage.provider == "local"
        assert not uow.committed
        assert repo.audit == []

    def test_a_retired_provider_is_not_a_valid_command(self) -> None:
        with pytest.raises(ValidationError, match="provider"):
            command(provider="azure")

    async def test_needs_write_settings(self) -> None:
        use_case = UpdateStorageSettings(
            _StorageRepo(),  # type: ignore[arg-type]
            _CONNECTION,
            uow=FakeUnitOfWork(),
        )
        with pytest.raises(InsufficientPermissionsError):
            await use_case.execute(make_user(), command())


class TestGetStorageSettings:
    async def test_carries_the_env_connection_without_a_secret(self) -> None:
        use_case = GetStorageSettings(_StorageRepo(), _CONNECTION)  # type: ignore[arg-type]

        result = await use_case.execute(writer())

        dumped = result.model_dump()
        assert dumped["connection"] == {
            "local_dir": "/app/media",
            "endpoint_url": "http://seaweedfs:8333",
            "bucket": "objects",
            "region": "us-east-1",
            "access_key": "glados",
            "secret_configured": True,
        }
        assert "secret_key" not in dumped


class TestMigrateStorage:
    async def test_refuses_to_run(self) -> None:
        uow = FakeUnitOfWork()
        use_case = MigrateStorage(_StorageRepo(), lambda settings: _Adapter(), uow)  # type: ignore[arg-type,return-value]

        with pytest.raises(StorageSwitchFrozenError):
            await use_case.execute(writer(), command(provider="local"))

        assert not uow.committed

    async def test_checks_the_permission_first(self) -> None:
        use_case = MigrateStorage(_StorageRepo(), lambda settings: _Adapter(), FakeUnitOfWork())  # type: ignore[arg-type,return-value]
        with pytest.raises(InsufficientPermissionsError):
            await use_case.execute(make_user(), command())


class TestStorageConnectionCheck:
    async def test_tests_the_active_provider(self) -> None:
        seen: list[AdminStorageSettings] = []

        def factory(settings: AdminStorageSettings) -> IStoragePort:
            seen.append(settings)
            return _Adapter()  # type: ignore[return-value]

        repo = _StorageRepo(provider="s3")
        await CheckStorageConnection(repo, factory).execute(writer())  # type: ignore[arg-type]

        assert [s.provider for s in seen] == ["s3"]

    async def test_a_failing_provider_becomes_a_connection_error(self) -> None:
        def factory(settings: AdminStorageSettings) -> IStoragePort:
            return _Adapter(OSError("unreachable"))  # type: ignore[return-value]

        repo = _StorageRepo()
        with pytest.raises(StorageConnectionError, match="unreachable"):
            await CheckStorageConnection(repo, factory).execute(writer())  # type: ignore[arg-type]

    async def test_needs_write_settings(self) -> None:
        with pytest.raises(InsufficientPermissionsError):
            await CheckStorageConnection(_StorageRepo(), lambda s: _Adapter()).execute(  # type: ignore[arg-type,return-value]
                make_user()
            )
