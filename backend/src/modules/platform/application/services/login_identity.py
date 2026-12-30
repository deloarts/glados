"""Keeps a username or e-mail address free of other accounts.

Sign-in takes either of the two and ignores upper and lower case, so an account
may hold neither a name nor an address that another account signs in with, not
even across the two fields. Two unique indexes hold the rule within each field;
across the fields only this check does.
"""

from src.modules.platform.domain.exceptions import EmailAlreadyExistsError
from src.modules.platform.domain.exceptions import UsernameAlreadyExistsError
from src.modules.platform.ports.outbound.repositories.user_repository import IUserRepository


async def _taken(repo: IUserRepository, identifier: str, own_id: int | None) -> bool:
    holders = (
        await repo.get_by_username_ci(identifier),
        await repo.get_by_email_ci(identifier),
    )
    return any(holder is not None and holder.id != own_id for holder in holders)


async def assert_username_free(
    repo: IUserRepository, username: str, *, own_id: int | None = None
) -> None:
    if await _taken(repo, username, own_id):
        raise UsernameAlreadyExistsError(f"Username {username!r} is already taken.")


async def assert_email_free(
    repo: IUserRepository, email: str, *, own_id: int | None = None
) -> None:
    if await _taken(repo, email, own_id):
        raise EmailAlreadyExistsError(f"Email {email!r} is already taken.")
