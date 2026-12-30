"""
Abstract interface for user persistence. The application layer depends
on this, never on the concrete SQLAlchemy implementation.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from typing import runtime_checkable

from src.modules.platform.domain.entities.user import User


@dataclass
class UserFilterDto:
    skip: int | None = None
    limit: int | None = None
    id: int | None = None
    username: str | None = None
    full_name: str | None = None
    email: str | None = None
    is_active: bool | None = None
    is_service_account: bool | None = None
    search: str | None = None
    # False keeps `search` to username and full name, for the user directory
    # every signed-in user reads, so the search cannot probe e-mail addresses.
    search_includes_email: bool = True
    order_by: str | None = None
    order_dir: str | None = None


@runtime_checkable
class IUserRepository(Protocol):
    async def get_by_id(self, id: int) -> User | None: ...

    async def get_by_id_fresh(self, id: int) -> User | None:
        """The user as the database holds it now. get_by_id may answer with
        what this session read earlier, also across a commit."""
        ...

    async def get_for_update(self, id: int) -> User | None:
        """The user as the database holds it now, with the row locked until
        the transaction ends. `save` writes every field, so a use case that
        changes a user loads it with this after any slow step, or it would
        write back what somebody else changed meanwhile."""
        ...

    async def get_by_username(self, username: str) -> User | None: ...

    async def get_by_email(self, email: str) -> User | None: ...

    async def get_by_username_ci(self, username: str) -> User | None:
        """Case-insensitive username lookup, username only (unlike
        get_by_username_or_email, which also matches the e-mail column),
        used by PDM user matching (application.services.pdm_users.
        resolve_pdm_user, ListPdmUsers) to guess a link from a vault
        user's login name."""
        ...

    async def get_by_email_ci(self, email: str) -> User | None:
        """Case-insensitive e-mail lookup, used by ListPdmUsers as the
        fallback match for a vault user whose username did not resolve to
        a Glados user."""
        ...

    async def get_by_username_or_email(self, identifier: str) -> User | None:
        """
        Resolve a login identifier that may be either a username or an e-mail
        address. Matching is case-insensitive and ignores surrounding
        whitespace. Returns inactive users too, the active check belongs to
        the use case, as with get_by_username/get_by_email.
        """
        ...

    async def get_by_rfid(self, rfid: str) -> User | None:
        """
        Resolves an RFID tag to its active owning user, or None, through the
        HMAC lookup index in O(1) (see SqlAlchemyUserRepository.get_by_rfid).
        Only reads.
        """
        ...

    async def get_multi(self, filters: UserFilterDto) -> tuple[int, list[User]]: ...

    async def save(self, user: User) -> User:
        """
        Insert or update without committing. The implementation decides
        whether to INSERT or UPDATE based on whether user.id already exists.
        """
        ...

    async def stamp_login(
        self,
        user_id: int,
        *,
        expected_hash: str,
        expected_token_version: int,
        last_logged_in: datetime,
        password_verified_at: datetime | None,
    ) -> bool:
        """Records a completed login without committing, and writes nothing
        else. Returns False, with nothing written, when the account is no
        longer active or its password or token version changed since the
        login read it. None leaves `password_verified_at` as it is."""
        ...

    async def bump_token_version_of_active(self, exclude_ids: set[int]) -> list[int]:
        """Ends the sessions of every active user but the system user and
        `exclude_ids`, in one statement, without committing. Returns the ids
        of the users it changed."""
        ...

    async def remove_member_everywhere(self, member_id: int) -> list[int]:
        """Takes the user off the member list of every shared account,
        without committing. Returns the ids of those shared accounts."""
        ...

    async def delete(self, user: User) -> None:
        """Deletes the row without committing."""
        ...
