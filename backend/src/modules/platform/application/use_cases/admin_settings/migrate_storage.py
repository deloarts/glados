"""
The old storage migration, which copied every object to another provider and
then switched the settings. It refuses to run while storage switches are
frozen (domain/services/storage_switch.py): it listed the objects once, so an
upload made while it copied stayed behind on the old provider and was lost
after the switch. The background move per object replaces it.

The constructor keeps its dependencies so the routes and their wiring stay
as they are until that replacement removes them.
"""

from typing import NoReturn

from src.modules.platform.application.dto.admin_settings_dto.storage import (
    StorageMigrationProgressCallback,
)
from src.modules.platform.application.dto.admin_settings_dto.storage import (
    UpdateStorageSettingsCommand,
)
from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.services.settings_rules import SettingsRules
from src.modules.platform.domain.services.storage_switch import refuse_storage_migration
from src.modules.platform.ports.outbound.platform_settings_repository import (
    IPlatformSettingsRepository,
)
from src.modules.platform.ports.outbound.storage_port import IStorageAdapterFactory
from src.modules.platform.ports.outbound.unit_of_work_port import IUnitOfWork


class MigrateStorage:
    def __init__(
        self,
        repo: IPlatformSettingsRepository,
        storage_factory: IStorageAdapterFactory,
        uow: IUnitOfWork,
    ) -> None:
        self._repo = repo
        self._storage_factory = storage_factory
        self._uow = uow

    async def execute(
        self,
        actor: User,
        cmd: UpdateStorageSettingsCommand,
        progress: StorageMigrationProgressCallback | None = None,
    ) -> NoReturn:
        SettingsRules.assert_can_write(actor)
        refuse_storage_migration()
