"""Asks Ark to check its cloud tier. Requires write:settings."""

from src.modules.platform.application.dto.backup_dto import ArkCloudTestResult
from src.modules.platform.application.services.ark_calls import ask_ark
from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.services.settings_rules import SettingsRules
from src.modules.platform.ports.outbound.ark_client_port import IArkClient
from src.modules.platform.ports.outbound.unit_of_work_port import IUnitOfWork


class TestBackupCloud:
    def __init__(self, ark: IArkClient | None, *, uow: IUnitOfWork) -> None:
        self._ark = ark
        self._uow = uow

    async def execute(self, actor: User) -> ArkCloudTestResult:
        SettingsRules.assert_can_write(actor)
        result = await ask_ark(self._ark, self._uow, lambda ark: ark.test_cloud())
        return ArkCloudTestResult.model_validate(result)
