"""
Invalidates all active sessions for a user by incrementing token_version
and revoking all of their personal access tokens. Any JWT issued with a
lower version, or any revoked PAT, is rejected on the next request.

An administrator's forced logout also removes the account's passkeys, since it
is the answer to a lost or stolen device and a passkey would sign that device
straight back in. The route says so, never the comparison of actor and target:
signing oneself out everywhere keeps them.
"""

from src.modules.platform.application.dto.user_dto import UserResult
from src.modules.platform.application.mappers.user_mapper import UserMapper
from src.modules.platform.application.services.account_access import revoke_account_access
from src.modules.platform.application.services.lookup import found_or_raise
from src.modules.platform.application.services.security_audit import SecurityAudit
from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.events.user_events import UserForcedLogout
from src.modules.platform.domain.exceptions import UserNotFoundError
from src.modules.platform.domain.services.user_rules import UserRules
from src.modules.platform.domain.value_objects.security_event_type import SecurityEventType
from src.modules.platform.infrastructure.logging.logger import log
from src.modules.platform.ports.outbound.event_bus_port import IEventBus
from src.modules.platform.ports.outbound.repositories.passkey_repository import IPasskeyRepository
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


class ForceLogoutUser:
    def __init__(
        self,
        user_repo: IUserRepository,
        pat_repo: IPatRepository,
        session_repo: IUserSessionRepository,
        trusted_device_repo: ITrustedDeviceRepository,
        link_repo: IUserPdmLinkRepository,
        passkey_repo: IPasskeyRepository,
        *,
        event_bus: IEventBus,
        uow: IUnitOfWork,
        audit: SecurityAudit | None = None,
    ) -> None:
        self._repo = user_repo
        self._pats = pat_repo
        self._sessions = session_repo
        self._trusted_devices = trusted_device_repo
        self._links = link_repo
        self._passkeys = passkey_repo
        self._bus = event_bus
        self._uow = uow
        self._audit = audit or SecurityAudit.disabled()

    async def execute(
        self, actor: User, target_id: int, *, remove_passkeys: bool = False
    ) -> UserResult:
        target = found_or_raise(
            await self._repo.get_for_update(target_id),
            UserNotFoundError,
            f"User #{target_id} not found.",
        )

        UserRules.assert_can_force_logout(actor, target)

        target.token_version += 1
        saved = await self._repo.save(target)
        # The version bump already kills every session token; revoking the
        # rows too keeps the sessions list honest.
        revoked = await revoke_account_access(
            target.id,
            sessions=self._sessions,
            trusted_devices=self._trusted_devices,
            pats=self._pats,
            passkeys=self._passkeys if remove_passkeys else None,
        )
        await self._audit.record(
            SecurityEventType.SESSION_REVOKED,
            actor=actor,
            target_user=saved,
            detail={"scope": "forced", **revoked.as_detail()},
        )

        await self._bus.publish(UserForcedLogout(user_id=saved.id, actor_id=actor.id))
        await self._uow.commit()

        log.info(f"Force-logged out {target.username!r} (ID={target.id}).")
        return UserMapper.to_result(saved, await self._links.list_by_user(saved.id))
