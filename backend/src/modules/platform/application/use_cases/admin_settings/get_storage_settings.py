"""
Routes the /storage GET through the use-case layer, matching the
module's other GETs (GetAllAdminSettings, GetHostStats,
GetAdminSettingsAudit) instead of an inline permission check and direct
mapper call in the adapter. The connection comes from the env and is
injected, since the settings row does not hold it.
"""

from src.modules.platform.application.dto.admin_settings_dto.storage import (
    AdminStorageSettingsResult,
)
from src.modules.platform.application.mappers.admin_settings_mapper.storage import (
    StorageSettingsMapper,
)
from src.modules.platform.domain.entities.admin_settings.storage import StorageConnection
from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.services.settings_rules import SettingsRules
from src.modules.platform.ports.outbound.platform_settings_repository import (
    IPlatformSettingsRepository,
)


class GetStorageSettings:
    def __init__(self, repo: IPlatformSettingsRepository, connection: StorageConnection) -> None:
        self._repo = repo
        self._connection = connection

    async def execute(self, actor: User) -> AdminStorageSettingsResult:
        SettingsRules.assert_can_read(actor)
        settings = await self._repo.get_storage()
        return StorageSettingsMapper.storage_to_result(settings, self._connection)
