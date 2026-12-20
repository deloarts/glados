"""
Verify that the active storage provider answers, reached through the
connection in the env. Requires write:settings.
"""

from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.exceptions import StorageConnectionError
from src.modules.platform.domain.services.settings_rules import SettingsRules
from src.modules.platform.ports.outbound.platform_settings_repository import (
    IPlatformSettingsRepository,
)
from src.modules.platform.ports.outbound.storage_port import IStorageAdapterFactory


class TestStorageConnection:
    def __init__(
        self, repo: IPlatformSettingsRepository, storage_factory: IStorageAdapterFactory
    ) -> None:
        self._repo = repo
        self._storage_factory = storage_factory

    async def execute(self, actor: User) -> None:
        SettingsRules.assert_can_write(actor)

        current = await self._repo.get_storage()
        # A connection missing from the env raises StorageMigrationError from
        # the factory itself, already a DomainError mapped to 400, so it
        # propagates.
        adapter = self._storage_factory(current)

        try:
            await adapter.test_connection()
        except Exception as exc:
            raise StorageConnectionError(str(exc)) from exc
