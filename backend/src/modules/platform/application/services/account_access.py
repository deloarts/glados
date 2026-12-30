"""Ending the access an account already has. Every use case that shuts an
account out calls this, so what ends is written down once: its sessions, its
trusted devices and its personal access tokens. Passkeys go only where the
caller hands over their repository, because a deactivated or signed-out person
usually keeps them.

Nothing here commits. The callers also raise the user's token version, which
refuses the tokens themselves, a login waiting for its code included.
"""

from dataclasses import dataclass
from uuid import UUID

from src.modules.platform.application.services.security_audit import SecurityAudit
from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.events.user_events import UserDeactivated
from src.modules.platform.domain.value_objects.security_event_type import SecurityEventType
from src.modules.platform.infrastructure.logging.logger import log
from src.modules.platform.ports.outbound.event_bus_port import IEventBus
from src.modules.platform.ports.outbound.repositories.passkey_repository import IPasskeyRepository
from src.modules.platform.ports.outbound.repositories.pat_repository import IPatRepository
from src.modules.platform.ports.outbound.repositories.trusted_device_repository import (
    ITrustedDeviceRepository,
)
from src.modules.platform.ports.outbound.repositories.user_repository import IUserRepository
from src.modules.platform.ports.outbound.repositories.user_session_repository import (
    IUserSessionRepository,
)
from src.modules.platform.ports.outbound.user_held_credentials_port import IUserHeldCredentials


@dataclass(frozen=True)
class RevokedAccess:
    sessions: int
    personal_access_tokens: int
    passkeys: int

    def as_detail(self) -> dict[str, object]:
        """For the security log. Passkeys are named only when some went."""
        detail: dict[str, object] = {
            "sessions": self.sessions,
            "personal_access_tokens": self.personal_access_tokens,
        }
        if self.passkeys:
            detail["passkeys"] = self.passkeys
        return detail


async def revoke_account_access(
    user_id: int,
    *,
    sessions: IUserSessionRepository,
    trusted_devices: ITrustedDeviceRepository,
    pats: IPatRepository | None,
    passkeys: IPasskeyRepository | None = None,
    keep_session: UUID | None = None,
) -> RevokedAccess:
    """`keep_session` spares the session that changed its own password."""
    ended = await sessions.revoke_all_for_user_except(user_id, keep_session)
    await trusted_devices.revoke_all_for_user(user_id)
    return RevokedAccess(
        sessions=ended,
        personal_access_tokens=await pats.revoke_all_for_user(user_id) if pats else 0,
        passkeys=await passkeys.delete_all_for_user(user_id) if passkeys else 0,
    )


def mark_inactive(user: User) -> None:
    """Deactivates the account and refuses every token it was given. The
    caller saves it, then calls finish_deactivation."""
    user.is_active = False
    user.token_version += 1


async def finish_deactivation(
    actor: User,
    user: User,
    *,
    users: IUserRepository,
    sessions: IUserSessionRepository,
    trusted_devices: ITrustedDeviceRepository,
    pats: IPatRepository | None,
    time_tracking_credentials: IUserHeldCredentials | None,
    audit: SecurityAudit,
    event_bus: IEventBus,
) -> None:
    """What follows once an active account was saved as inactive. Password and
    passkeys stay, for the day it is activated again. The person leaves every
    shared account, because a shared account with an inactive member can no
    longer be saved, and is not put back on reactivation."""
    revoked = await revoke_account_access(
        user.id, sessions=sessions, trusted_devices=trusted_devices, pats=pats
    )
    if time_tracking_credentials is not None:
        await time_tracking_credentials.delete_for_user(user.id)
    left = await users.remove_member_everywhere(user.id)
    detail = revoked.as_detail()
    if left:
        detail["left_shared_accounts"] = left
        log.info(f"Removed user ID={user.id} from the shared account(s) {left}.")
    await audit.record(
        SecurityEventType.USER_DEACTIVATED, actor=actor, target_user=user, detail=detail
    )
    await event_bus.publish(UserDeactivated(user_id=user.id, actor_id=actor.id))
