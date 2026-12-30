"""
Soft-deletes a user by setting is_active=False, recorded in the security
log as a deactivation. It ends the account's sessions, tokens and trusted
devices as deactivating through an update does (account_access.py).
All linked records (orders, items, files, etc.) are preserved intact, except the
user's time tracking credentials, which deactivation deletes.
"""

from src.modules.platform.application.dto.user_dto import UserResult
from src.modules.platform.application.mappers.user_mapper import UserMapper
from src.modules.platform.application.services.account_access import finish_deactivation
from src.modules.platform.application.services.account_access import mark_inactive
from src.modules.platform.application.services.lookup import found_or_raise
from src.modules.platform.application.services.schedule_recompute_port import ScheduleRecompute
from src.modules.platform.application.services.schedule_recompute_port import (
    recompute_schedule_after_commit,
)
from src.modules.platform.application.services.security_audit import SecurityAudit
from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.exceptions import UserNotFoundError
from src.modules.platform.domain.services.user_rules import UserRules
from src.modules.platform.infrastructure.logging.logger import log
from src.modules.platform.ports.outbound.event_bus_port import IEventBus
from src.modules.platform.ports.outbound.repositories.pat_repository import IPatRepository
from src.modules.platform.ports.outbound.repositories.trusted_device_repository import (
    ITrustedDeviceRepository,
)
from src.modules.platform.ports.outbound.repositories.user_pdm_link_repository import (
    IUserPdmLinkRepository,
)
from src.modules.platform.ports.outbound.repositories.user_repository import IUserRepository
from src.modules.platform.ports.outbound.repositories.user_session_repository import (
    IUserSessionRepository,
)
from src.modules.platform.ports.outbound.unit_of_work_port import IUnitOfWork
from src.modules.platform.ports.outbound.user_held_credentials_port import IUserHeldCredentials


class DeleteUser:
    def __init__(
        self,
        user_repo: IUserRepository,
        link_repo: IUserPdmLinkRepository,
        session_repo: IUserSessionRepository,
        trusted_device_repo: ITrustedDeviceRepository,
        pat_repo: IPatRepository,
        *,
        event_bus: IEventBus,
        uow: IUnitOfWork,
        time_tracking_credentials_repo: IUserHeldCredentials | None = None,
        audit: SecurityAudit | None = None,
        recompute_schedule: ScheduleRecompute | None = None,
    ) -> None:
        """`recompute_schedule` runs after the commit, since a deactivated
        person's minutes no longer count for their crews."""
        self._recompute = recompute_schedule
        self._repo = user_repo
        self._links = link_repo
        self._sessions = session_repo
        self._trusted_devices = trusted_device_repo
        self._pats = pat_repo
        self._bus = event_bus
        self._uow = uow
        self._time_tracking_credentials = time_tracking_credentials_repo
        self._audit = audit or SecurityAudit.disabled()

    async def execute(self, actor: User, target_id: int) -> UserResult:
        target = found_or_raise(
            await self._repo.get_for_update(target_id),
            UserNotFoundError,
            f"User #{target_id} not found.",
        )

        UserRules.assert_can_delete(actor, target)

        saved = target
        if target.is_active:
            mark_inactive(target)
            saved = await self._repo.save(target)
            await finish_deactivation(
                actor,
                saved,
                users=self._repo,
                sessions=self._sessions,
                trusted_devices=self._trusted_devices,
                pats=self._pats,
                time_tracking_credentials=self._time_tracking_credentials,
                audit=self._audit,
                event_bus=self._bus,
            )
        await self._uow.commit()
        await recompute_schedule_after_commit(
            self._recompute, after="deactivating a user, which is committed."
        )

        log.info(f"Deactivated user {target.username!r} (ID={target.id}).")
        return UserMapper.to_result(saved, await self._links.list_by_user(saved.id))
