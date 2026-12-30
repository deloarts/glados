"""
Orchestrates user updates: enforces permissions, re-checks username, email, and rfid uniqueness,
validates and hashes a new password alongside the auth_provider transitions that invalidate or
require one, indexes rfid values, and resolves role flags.

A user changing their own password must give the current one, checked through the login throttle
(password_confirmation.py), so a session left open cannot be turned into a changed password. An
administrator setting someone else's password is not asked for it. A changed password ends the
account's other sessions and revokes its trusted devices and personal access tokens, so changing
it recovers an account whose password was known to someone else. An administrator's reset also
removes the passkeys and refuses a login that waits for its second factor. A user changing the own
password chooses whether the passkeys go.

Deactivating an account ends its sessions, tokens and trusted devices (account_access.py), and
reactivating one ends whatever an older deactivation left behind, so old access never comes back.

The row is read again under a lock after the password check, because it is written whole: a change
an administrator made meanwhile must not be written back.

Time tracking credentials belong to a person: turning an account that holds them into a shared or
service account is refused until they are removed, and deactivating an account deletes them.

Group memberships follow the permissions: only a write:settings holder changes them, never on
their own account, and a change that adds or removes a group tells the user their permissions
changed.

A changed password, deactivation, reactivation, change of direct permissions and change of
group memberships are each recorded in the security log, in the transaction of the update.
"""

from collections.abc import Awaitable
from collections.abc import Callable
from typing import Any

from src.modules.platform.application.dto.user_dto import UpdateUserCommand
from src.modules.platform.application.dto.user_dto import UserResult
from src.modules.platform.application.mappers.user_mapper import UserMapper
from src.modules.platform.application.services.account_access import finish_deactivation
from src.modules.platform.application.services.account_access import mark_inactive
from src.modules.platform.application.services.account_access import revoke_account_access
from src.modules.platform.application.services.auth_settings import auth_settings_or_directory_off
from src.modules.platform.application.services.auth_settings import minimum_password_length
from src.modules.platform.application.services.login_identity import assert_email_free
from src.modules.platform.application.services.login_identity import assert_username_free
from src.modules.platform.application.services.lookup import found_or_raise
from src.modules.platform.application.services.schedule_recompute_port import ScheduleRecompute
from src.modules.platform.application.services.schedule_recompute_port import (
    recompute_schedule_after_commit,
)
from src.modules.platform.application.services.security_audit import SecurityAudit
from src.modules.platform.application.services.user_group_membership import validated_group_ids
from src.modules.platform.application.use_cases.user.password_confirmation import (
    PasswordConfirmation,
)
from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.events.user_events import UserPermissionsChanged
from src.modules.platform.domain.exceptions import CurrentPasswordRequiredError
from src.modules.platform.domain.exceptions import InactiveUserError
from src.modules.platform.domain.exceptions import InvalidTokenError
from src.modules.platform.domain.exceptions import PasswordCriteriaError
from src.modules.platform.domain.exceptions import RfidAlreadyExistsError
from src.modules.platform.domain.exceptions import UserNotFoundError
from src.modules.platform.domain.services.user_rules import UserRules
from src.modules.platform.domain.value_objects.auth_provider import AuthProvider
from src.modules.platform.domain.value_objects.security_event_type import SecurityEventType
from src.modules.platform.infrastructure.logging.context import current_session_id
from src.modules.platform.infrastructure.logging.logger import log
from src.modules.platform.infrastructure.security.hashing import is_unusable_hash
from src.modules.platform.infrastructure.security.hashing import unusable_password_hash
from src.modules.platform.infrastructure.security.rfid import rfid_lookup
from src.modules.platform.ports.outbound.event_bus_port import IEventBus
from src.modules.platform.ports.outbound.platform_settings_repository import (
    IPlatformSettingsRepository,
)
from src.modules.platform.ports.outbound.repositories.passkey_repository import IPasskeyRepository
from src.modules.platform.ports.outbound.repositories.pat_repository import IPatRepository
from src.modules.platform.ports.outbound.repositories.trusted_device_repository import (
    ITrustedDeviceRepository,
)
from src.modules.platform.ports.outbound.repositories.user_group_repository import (
    IUserGroupRepository,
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


class UpdateUser:
    def __init__(
        self,
        user_repo: IUserRepository,
        hash_fn: Callable[[str], Awaitable[str]],
        session_repo: IUserSessionRepository,
        trusted_device_repo: ITrustedDeviceRepository,
        link_repo: IUserPdmLinkRepository,
        *,
        event_bus: IEventBus,
        uow: IUnitOfWork,
        settings_repo: IPlatformSettingsRepository,
        passkey_repo: IPasskeyRepository,
        time_tracking_credentials_repo: IUserHeldCredentials | None = None,
        group_repo: IUserGroupRepository | None = None,
        pat_repo: IPatRepository | None = None,
        password_confirmation: PasswordConfirmation | None = None,
        audit: SecurityAudit | None = None,
        recompute_schedule: ScheduleRecompute | None = None,
    ) -> None:
        """`recompute_schedule` runs after a person was deactivated or
        reactivated, since their minutes count for their crews."""
        self._recompute = recompute_schedule
        self._repo = user_repo
        self._hash = hash_fn
        self._sessions = session_repo
        self._trusted_devices = trusted_device_repo
        self._links = link_repo
        self._passkeys = passkey_repo
        self._bus = event_bus
        self._uow = uow
        self._time_tracking_credentials = time_tracking_credentials_repo
        self._groups = group_repo
        self._pats = pat_repo
        self._password_confirmation = password_confirmation
        self._audit = audit or SecurityAudit.disabled()
        self._settings = settings_repo

    async def execute(
        self,
        actor: User,
        target_id: int,
        cmd: UpdateUserCommand,
        *,
        client_ip: str | None = None,
    ) -> UserResult:
        target = await self._load_for_update(actor, target_id, cmd, client_ip)

        # Only the provided fields, and None never clears one: every column a
        # user update writes is required, but for the RFID tag.
        data = {
            key: value
            for key, value in cmd.model_dump(
                exclude_unset=True, exclude={"current_password", "remove_passkeys"}
            ).items()
            if value is not None or key == "rfid"
        }

        await self._assert_username_available(actor, target, data)
        await self._assert_email_available(target, data)
        await self._apply_rfid(target, data)

        # Permission-flag resolution (who can change what)
        data = UserRules.resolve_permission_flags(actor, target, data)
        # Unchanged permissions are not judged again, so an account whose
        # stored set breaks a rule can still save its preferences.
        if "permissions" in data and set(data["permissions"]) != set(target.permissions):
            UserRules.assert_permissions_assignable(target, list(data["permissions"]))

        password_changed = await self._resolve_password(data, target)
        await self._resolve_shared_account_members(data, target)

        # Apply changes to entity
        groups_before = list(target.group_ids)
        permissions_before = list(target.permissions)
        was_active = target.is_active
        for key, value in data.items():
            if hasattr(target, key):
                setattr(target, key, value)
        if "group_ids" in data:
            target.group_ids = await validated_group_ids(
                self._groups, target, list(data["group_ids"])
            )

        await self._assert_time_tracking_credentials_allowed(target)
        deactivated = was_active and not target.is_active
        reactivated = target.is_active and not was_active
        if deactivated:
            mark_inactive(target)
        elif reactivated or (password_changed and actor.id != target.id):
            target.token_version += 1
        saved = await self._repo.save(target)

        if password_changed:
            await self._revoke_credentials_after_password_change(
                actor, target, remove_passkeys=actor.id != target.id or bool(cmd.remove_passkeys)
            )
        if deactivated:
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
        elif reactivated:
            await revoke_account_access(
                saved.id,
                sessions=self._sessions,
                trusted_devices=self._trusted_devices,
                pats=self._pats,
            )

        await self._record_security_events(
            actor,
            saved,
            password_changed=password_changed,
            reactivated=reactivated,
            permissions_before=permissions_before,
            groups_before=groups_before,
        )

        if "permissions" in data or saved.group_ids != groups_before:
            await self._bus.publish(UserPermissionsChanged(user_id=saved.id, actor_id=actor.id))
        await self._uow.commit()
        await self._recompute_after_activation(saved, was_active)

        log.info(f"Updated user {target.username!r} (ID={target.id}).")

        return UserMapper.to_result(saved, await self._links.list_by_user(saved.id))

    async def _recompute_after_activation(self, saved: User, was_active: bool) -> None:
        if saved.is_active != was_active:
            await recompute_schedule_after_commit(
                self._recompute, after="a user was activated or deactivated, which is committed."
            )

    async def _load_for_update(
        self, actor: User, target_id: int, cmd: UpdateUserCommand, client_ip: str | None
    ) -> User:
        """The locked account, once the actor may change it and has proven the
        current password for a new one of their own."""
        target = found_or_raise(
            await self._repo.get_by_id(target_id),
            UserNotFoundError,
            f"User #{target_id} not found.",
        )

        UserRules.assert_can_update(actor, target)

        # Before anything else is judged or changed, since proving the
        # password re-reads the account and ends the read transaction.
        confirmed: tuple[str, int] | None = None
        if actor.id == target.id and cmd.password:
            confirmed = (target.hashed_password, target.token_version)
            await self._confirm_own_password(actor, target, cmd.current_password, client_ip)

        target = found_or_raise(
            await self._repo.get_for_update(target_id),
            UserNotFoundError,
            f"User #{target_id} not found.",
        )
        UserRules.assert_can_update(actor, target)
        if actor.id == target.id and not target.is_active:
            raise InactiveUserError("Account is inactive.")
        # An administrator's password reset or forced logout during the check
        # wins, or whoever knew the old password would take the account back.
        if confirmed and confirmed != (target.hashed_password, target.token_version):
            raise InvalidTokenError("Session invalidated")
        return target

    async def _record_security_events(
        self,
        actor: User,
        saved: User,
        *,
        password_changed: bool,
        reactivated: bool,
        permissions_before: list[str],
        groups_before: list[int],
    ) -> None:
        """One security log entry per kind of change the update made. A
        deactivation records its own (account_access.py)."""
        if password_changed:
            await self._audit.record(
                SecurityEventType.PASSWORD_CHANGED,
                actor=actor,
                target_user=saved,
                detail={"by_self": actor.id == saved.id, "auth_provider": saved.auth_provider},
            )
        if reactivated:
            await self._audit.record(
                SecurityEventType.USER_REACTIVATED, actor=actor, target_user=saved
            )
        permissions_changed = _difference(permissions_before, saved.permissions)
        if permissions_changed:
            await self._audit.record(
                SecurityEventType.USER_PERMISSIONS_CHANGED,
                actor=actor,
                target_user=saved,
                detail=permissions_changed,
            )
        groups_changed = _difference(groups_before, saved.group_ids)
        if groups_changed:
            await self._audit.record(
                SecurityEventType.USER_GROUPS_CHANGED,
                actor=actor,
                target_user=saved,
                detail=groups_changed,
            )

    async def _assert_time_tracking_credentials_allowed(self, target: User) -> None:
        """Runs on the resolved target, so it sees the shared and service
        flags as they would be saved."""
        if self._time_tracking_credentials is None or UserRules.is_personal_account(target):
            return
        UserRules.assert_time_tracking_credentials_allowed(
            target,
            has_credentials=await self._time_tracking_credentials.exists_for_user(target.id),
        )

    async def _assert_username_available(
        self, actor: User, target: User, data: dict[str, Any]
    ) -> None:
        if "username" not in data:
            return
        UserRules.assert_can_rename(target, data["username"])
        # The own account page sends the whole form back, so an unchanged name
        # is not judged again.
        if data["username"] != target.username:
            auth = await auth_settings_or_directory_off(self._settings)
            UserRules.assert_can_change_username(actor, target, ldap_enabled=auth.ldap_enabled)
            await assert_username_free(self._repo, data["username"], own_id=target.id)

    async def _assert_email_available(self, target: User, data: dict[str, Any]) -> None:
        if "email" not in data:
            return
        if data["email"] != target.email:
            await assert_email_free(self._repo, data["email"], own_id=target.id)

    async def _apply_rfid(self, target: User, data: dict[str, Any]) -> None:
        if "rfid" not in data:
            return
        rfid = data.pop("rfid")
        if rfid is not None:
            existing = await self._repo.get_by_rfid(rfid)
            if existing and existing.id != target.id:
                raise RfidAlreadyExistsError(
                    "The given RFID is already assigned to another account."
                )
            data["rfid_lookup"] = rfid_lookup(rfid)
        else:
            data["rfid_lookup"] = None

    async def _resolve_password(self, data: dict[str, Any], target: User) -> bool:
        """Deliberately called *after* resolve_permission_flags, because
        that call decides the resulting auth_provider, silently reverting
        it for a self-update. Checking beforehand would let a directory
        user send {password, auth_provider: "local"} and walk away with a
        working local password on an account whose provider was reverted
        to ldap. Returns whether the stored password hash changed, for the
        caller's post-save session/device revocation."""
        resulting_provider = data.get("auth_provider", target.auth_provider)
        provider_changed = resulting_provider != target.auth_provider
        password_changed = False

        if "password" in data:
            if not data["password"]:
                del data["password"]
            else:
                UserRules.assert_password_change_allowed(resulting_provider)
                UserRules.assert_password_strength(
                    data["password"], await minimum_password_length(self._settings)
                )
                data["hashed_password"] = await self._hash(data.pop("password"))
                password_changed = True

        if provider_changed and resulting_provider == AuthProvider.LDAP:
            # Moving onto the directory: the local password stops working now,
            # not whenever this row happens to be touched next.
            data["hashed_password"] = unusable_password_hash()
            password_changed = True
        elif provider_changed and is_unusable_hash(target.hashed_password) and not password_changed:
            # Coming back off the directory. The stored hash is still the
            # sentinel, so without a password in this same request the save
            # would produce an account nobody can ever sign in to.
            raise PasswordCriteriaError(
                "Moving this account off the directory requires a password: "
                "it has no local one to fall back on."
            )

        return password_changed

    async def _confirm_own_password(
        self, actor: User, target: User, current_password: str | None, client_ip: str | None
    ) -> None:
        """Proves the actor's current password before they set a new one.
        A directory account is refused outright, as _resolve_password would
        refuse it, rather than being asked for a password it cannot change."""
        UserRules.assert_password_change_allowed(target.auth_provider)
        if not current_password:
            raise CurrentPasswordRequiredError(
                "Changing your own password requires your current password."
            )
        if self._password_confirmation is None:
            raise RuntimeError("UpdateUser needs a PasswordConfirmation for own password changes.")
        await self._password_confirmation.confirm(actor, current_password, client_ip=client_ip)

    async def _resolve_shared_account_members(self, data: dict[str, Any], target: User) -> None:
        """Forced empty once is_shared_account resolves false, otherwise
        every added id must be a valid operator candidate. A member already on
        the list is not judged again, so one who became inactive does not
        block every later change of the shared account."""
        resulting_is_shared_account = data.get("is_shared_account", target.is_shared_account)
        if not resulting_is_shared_account:
            if target.member_ids or data.get("member_ids"):
                data["member_ids"] = []
        elif "member_ids" in data:
            validated_member_ids: list[int] = []
            for member_id in data["member_ids"]:
                if member_id not in target.member_ids:
                    UserRules.assert_valid_shared_account_member(
                        target_id=target.id, candidate=await self._repo.get_by_id_fresh(member_id)
                    )
                validated_member_ids.append(member_id)
            data["member_ids"] = validated_member_ids

    async def _revoke_credentials_after_password_change(
        self, actor: User, target: User, *, remove_passkeys: bool
    ) -> None:
        """A changed password ends every other session, un-trusts every
        device and revokes every personal access token, since any of them
        may have been obtained with the old password. When the user changed
        it themselves, the session that made the change survives (via
        current_session_id); an admin changing someone else's password
        revokes all of the target's sessions, the admin's own session
        belongs to a different account and is not at stake."""
        revoked = await revoke_account_access(
            target.id,
            sessions=self._sessions,
            trusted_devices=self._trusted_devices,
            pats=self._pats,
            passkeys=self._passkeys if remove_passkeys else None,
            keep_session=current_session_id() if actor.id == target.id else None,
        )
        if revoked.passkeys:
            await self._audit.record(
                SecurityEventType.PASSKEY_REMOVED,
                actor=actor,
                target_user=target,
                detail={"scope": "all", "count": revoked.passkeys, "reason": "password_changed"},
            )
        if revoked.personal_access_tokens:
            await self._audit.record(
                SecurityEventType.PAT_REVOKED,
                actor=actor,
                target_user=target,
                detail={
                    "scope": "all",
                    "count": revoked.personal_access_tokens,
                    "reason": "password_changed",
                },
            )
        log.info(
            f"Password change for user ID={target.id}: revoked {revoked.sessions} other "
            f"session(s), {revoked.personal_access_tokens} personal access token(s), "
            f"{revoked.passkeys} passkey(s) and all trusted devices."
        )


def _difference[T: (str, int)](before: list[T], after: list[T]) -> dict[str, list[T]]:
    """What `after` added to and removed from `before`, empty when nothing
    changed."""
    added = sorted(set(after) - set(before))
    removed = sorted(set(before) - set(after))
    if not added and not removed:
        return {}
    return {"added": added, "removed": removed}
