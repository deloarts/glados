"""
Invalidates sessions for all non-system active users in one operation and
removes their passkeys, as an administrator's forced logout of one user does.
The administrator who runs it keeps the own session and passkeys.
"""

from src.modules.platform.application.services.account_access import revoke_account_access
from src.modules.platform.application.services.security_audit import SecurityAudit
from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.exceptions import InsufficientPermissionsError
from src.modules.platform.domain.value_objects.permission import Permission
from src.modules.platform.domain.value_objects.security_event_type import SecurityEventType
from src.modules.platform.infrastructure.logging.logger import log
from src.modules.platform.ports.outbound.repositories.passkey_repository import IPasskeyRepository
from src.modules.platform.ports.outbound.repositories.pat_repository import IPatRepository
from src.modules.platform.ports.outbound.repositories.trusted_device_repository import (
    ITrustedDeviceRepository,
)
from src.modules.platform.ports.outbound.repositories.user_repository import IUserRepository
from src.modules.platform.ports.outbound.repositories.user_session_repository import (
    IUserSessionRepository,
)
from src.modules.platform.ports.outbound.unit_of_work_port import IUnitOfWork


class ForceLogoutAllUsers:
    def __init__(
        self,
        user_repo: IUserRepository,
        pat_repo: IPatRepository,
        session_repo: IUserSessionRepository,
        trusted_device_repo: ITrustedDeviceRepository,
        passkey_repo: IPasskeyRepository,
        *,
        uow: IUnitOfWork,
        audit: SecurityAudit | None = None,
    ) -> None:
        self._repo = user_repo
        self._pats = pat_repo
        self._sessions = session_repo
        self._trusted_devices = trusted_device_repo
        self._passkeys = passkey_repo
        self._uow = uow
        self._audit = audit or SecurityAudit.disabled()

    async def execute(self, actor: User) -> int:
        """Returns the number of users logged out."""
        if not actor.has_permission(Permission.WRITE_SETTINGS):
            raise InsufficientPermissionsError(
                f"User #{actor.id} ({actor.username!r}) "
                "does not have permission to logout all users."
            )

        user_ids = await self._repo.bump_token_version_of_active({actor.id})
        passkeys = 0
        for user_id in user_ids:
            revoked = await revoke_account_access(
                user_id,
                sessions=self._sessions,
                trusted_devices=self._trusted_devices,
                pats=self._pats,
                passkeys=self._passkeys,
            )
            passkeys += revoked.passkeys
        count = len(user_ids)
        # One entry for the whole action rather than one per user, which
        # names everyone it signed out only in the app log.
        await self._audit.record(
            SecurityEventType.SESSION_REVOKED,
            actor=actor,
            detail={"scope": "forced_all_users", "users": count, "passkeys": passkeys},
        )
        await self._uow.commit()

        log.info(f"Force-logged out {count} users.")
        return count
