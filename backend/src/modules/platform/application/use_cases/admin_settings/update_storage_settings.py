"""
Saves the storage settings an admin may change: whether storage is enabled,
the backup schedule and the disk warning. The provider must stay what it is
while switches are frozen (domain/services/storage_switch.py), and the
connection to it comes from the env, so neither is changed here.
"""

from src.modules.platform.application.dto.admin_settings_dto.storage import (
    AdminStorageSettingsResult,
)
from src.modules.platform.application.dto.admin_settings_dto.storage import (
    UpdateStorageSettingsCommand,
)
from src.modules.platform.application.mappers.admin_settings_mapper.storage import (
    StorageSettingsMapper,
)
from src.modules.platform.domain.entities.admin_settings.audit import AdminSettingsAuditEntry
from src.modules.platform.domain.entities.admin_settings.storage import AdminStorageSettings
from src.modules.platform.domain.entities.admin_settings.storage import StorageConnection
from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.services.settings_rules import SettingsRules
from src.modules.platform.domain.services.storage_switch import assert_provider_unchanged
from src.modules.platform.infrastructure.logging.logger import log
from src.modules.platform.ports.outbound.platform_settings_repository import (
    IPlatformSettingsRepository,
)
from src.modules.platform.ports.outbound.unit_of_work_port import IUnitOfWork


class UpdateStorageSettings:
    def __init__(
        self,
        repo: IPlatformSettingsRepository,
        connection: StorageConnection,
        *,
        uow: IUnitOfWork,
    ) -> None:
        self._repo = repo
        self._connection = connection
        self._uow = uow

    async def execute(
        self, actor: User, cmd: UpdateStorageSettingsCommand
    ) -> AdminStorageSettingsResult:
        SettingsRules.assert_can_write(actor)

        current = await self._repo.get_storage()
        assert_provider_unchanged(current.provider, cmd.provider)

        settings = AdminStorageSettings(
            id=1,
            provider=current.provider,
            enabled=cmd.enabled,
            backup_enabled=cmd.backup_enabled,
            backup_path=cmd.backup_path,
            backup_cron=cmd.backup_cron,
            backup_retention_count=cmd.backup_retention_count,
            disk_warning_percent=cmd.disk_warning_percent,
        )
        saved = await self._repo.save_storage(settings)

        await self._repo.append_audit(
            AdminSettingsAuditEntry.by_actor(
                actor,
                settings_domain="storage",
                summary=f"Storage settings updated by {actor.username} (provider={saved.provider}).",
            )
        )
        await self._uow.commit()

        log.info(f"Updated storage settings (provider={saved.provider}).")
        return StorageSettingsMapper.storage_to_result(saved, self._connection)
