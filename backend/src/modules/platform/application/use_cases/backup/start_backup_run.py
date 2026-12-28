"""Starts a backup, a restore test or a verification. Requires write:settings."""

from src.modules.platform.application.dto.backup_dto import ArkRunResult
from src.modules.platform.application.services.ark_calls import ask_ark
from src.modules.platform.domain.entities.ark import ArkRunTrigger
from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.services.settings_rules import SettingsRules
from src.modules.platform.infrastructure.logging.logger import log
from src.modules.platform.ports.outbound.ark_client_port import IArkClient
from src.modules.platform.ports.outbound.unit_of_work_port import IUnitOfWork


class StartBackupRun:
    def __init__(self, ark: IArkClient | None, *, uow: IUnitOfWork) -> None:
        self._ark = ark
        self._uow = uow

    async def execute(self, actor: User, trigger: ArkRunTrigger) -> ArkRunResult:
        SettingsRules.assert_can_write(actor)
        run = await ask_ark(self._ark, self._uow, lambda ark: ark.start_run(trigger.value))
        log.info("%s started the backup run %s (%s).", actor.username, run.id, trigger.value)
        return ArkRunResult.model_validate(run)
