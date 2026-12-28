"""Reads everything the backup part of the settings shows from Ark. Requires
read:settings."""

import asyncio

from src.modules.platform.application.dto.backup_dto import ArkBackupResult
from src.modules.platform.application.dto.backup_dto import ArkRunResult
from src.modules.platform.application.dto.backup_dto import ArkSourcesResult
from src.modules.platform.application.dto.backup_dto import ArkStatusResult
from src.modules.platform.application.dto.backup_dto import BackupConfigResult
from src.modules.platform.application.dto.backup_dto import BackupOverviewResult
from src.modules.platform.application.services.ark_calls import ask_ark
from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.services.settings_rules import SettingsRules
from src.modules.platform.ports.outbound.ark_client_port import IArkClient
from src.modules.platform.ports.outbound.unit_of_work_port import IUnitOfWork

RECENT_RUNS = 10


class GetBackupOverview:
    def __init__(self, ark: IArkClient | None, *, uow: IUnitOfWork) -> None:
        self._ark = ark
        self._uow = uow

    async def execute(self, actor: User) -> BackupOverviewResult:
        SettingsRules.assert_can_read(actor)
        if self._ark is None:
            return BackupOverviewResult(enabled=False)
        status, config, sources, runs, backups = await ask_ark(
            self._ark,
            self._uow,
            lambda ark: asyncio.gather(
                ark.status(),
                ark.get_config(),
                ark.get_sources(),
                ark.runs(RECENT_RUNS),
                ark.backups(),
            ),
        )
        return BackupOverviewResult(
            enabled=True,
            status=ArkStatusResult.model_validate(status),
            config=BackupConfigResult.model_validate(config),
            sources=ArkSourcesResult.model_validate(sources),
            runs=[ArkRunResult.model_validate(run) for run in runs],
            backups=[ArkBackupResult.model_validate(backup) for backup in backups],
        )
