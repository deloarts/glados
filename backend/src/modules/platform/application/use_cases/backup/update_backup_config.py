"""Changes when Ark backs up and how long it keeps backups. Requires
write:settings."""

from src.modules.platform.application.dto.backup_dto import BackupConfigResult
from src.modules.platform.application.dto.backup_dto import UpdateBackupConfigCommand
from src.modules.platform.application.services.ark_calls import ask_ark
from src.modules.platform.domain.entities.admin_settings.audit import AdminSettingsAuditEntry
from src.modules.platform.domain.entities.ark import BackupConfig
from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.services.settings_rules import SettingsRules
from src.modules.platform.ports.outbound.ark_client_port import IArkClient
from src.modules.platform.ports.outbound.backup_sources_port import IBackupConfigMirror
from src.modules.platform.ports.outbound.platform_settings_repository import (
    IPlatformSettingsRepository,
)
from src.modules.platform.ports.outbound.unit_of_work_port import IUnitOfWork


class UpdateBackupConfig:
    def __init__(
        self,
        ark: IArkClient | None,
        mirror: IBackupConfigMirror,
        settings_repo: IPlatformSettingsRepository,
        *,
        uow: IUnitOfWork,
    ) -> None:
        self._ark = ark
        self._mirror = mirror
        self._settings = settings_repo
        self._uow = uow

    async def execute(self, actor: User, cmd: UpdateBackupConfigCommand) -> BackupConfigResult:
        SettingsRules.assert_can_write(actor)
        config = BackupConfig(**cmd.model_dump())
        saved = await ask_ark(self._ark, self._uow, lambda ark: ark.put_config(config))
        await self._mirror.save(saved)
        await self._settings.append_audit(
            AdminSettingsAuditEntry.by_actor(
                actor,
                settings_domain="storage",
                summary=(
                    f"Backup settings updated by {actor.username} (hour={saved.hour_utc} UTC,"
                    f" keep_days={saved.keep_days}, keep_min={saved.keep_min},"
                    f" pre_migration_revisions={saved.pre_migration_revisions},"
                    f" restore_weekday={saved.restore_weekday})."
                ),
            )
        )
        await self._uow.commit()
        return BackupConfigResult.model_validate(saved)
