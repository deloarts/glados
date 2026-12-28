"""Confirms that a source lost files on purpose, so Ark backs it up again
instead of failing every run. Requires write:settings."""

from src.modules.platform.application.services.ark_calls import ask_ark
from src.modules.platform.domain.entities.admin_settings.audit import AdminSettingsAuditEntry
from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.services.settings_rules import SettingsRules
from src.modules.platform.ports.outbound.ark_client_port import IArkClient
from src.modules.platform.ports.outbound.platform_settings_repository import (
    IPlatformSettingsRepository,
)
from src.modules.platform.ports.outbound.unit_of_work_port import IUnitOfWork


class AcceptSourceShrink:
    def __init__(
        self,
        ark: IArkClient | None,
        settings_repo: IPlatformSettingsRepository,
        *,
        uow: IUnitOfWork,
    ) -> None:
        self._ark = ark
        self._settings = settings_repo
        self._uow = uow

    async def execute(self, actor: User, source_id: str) -> None:
        SettingsRules.assert_can_write(actor)
        await ask_ark(self._ark, self._uow, lambda ark: ark.accept_shrink(source_id))
        await self._settings.append_audit(
            AdminSettingsAuditEntry.by_actor(
                actor,
                settings_domain="storage",
                summary=f"Fewer files in the backup source {source_id} accepted by"
                f" {actor.username}.",
            )
        )
        await self._uow.commit()
