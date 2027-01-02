"""
Shared in-memory stand-ins for the unit of work and the event bus, the two
outbound ports nearly every use case test needs. A unit test uses these,
through the `fake_uow` and `fake_event_bus` fixtures or by importing the
classes, rather than defining its own copy.

Repository-shaped fakes stay in their test package or test file, because
they carry per-test seed data and are not interchangeable.
tests/unit/test_fakes_contract.py checks these fakes and every other
fakes module against their ports.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from src.modules.platform.domain.entities.user import User


class FakeUnitOfWork:
    """In-memory IUnitOfWork. Tracks both a flag and a call count for commit
    and rollback, so a test can assert whichever of the two it needs."""

    def __init__(self) -> None:
        self.committed = False
        self.rolled_back = False
        self.commits = 0
        self.rollbacks = 0

    async def commit(self) -> None:
        self.committed = True
        self.commits += 1

    async def rollback(self) -> None:
        self.rolled_back = True
        self.rollbacks += 1


class FakeEventBus:
    """In-memory IEventBus. Records every published event in order; publish
    never raises, matching the port's contract."""

    def __init__(self) -> None:
        self.published: list[Any] = []

    async def publish(self, event: Any) -> None:
        self.published.append(event)


class UserRowWrites:
    """The IUserRepository methods that lock, re-read or write single columns,
    for an in-memory user repository. It works on the `_users` or `users` dict
    the repository keeps by id; with one copy of each user, a fresh or locked
    read is a plain one."""

    def _rows(self) -> dict[int, User]:
        rows: dict[int, User] = getattr(self, "_users", None) or getattr(self, "users", {})
        return rows

    async def get_by_id_fresh(self, id: int) -> User | None:
        return self._rows().get(id)

    async def get_for_update(self, id: int) -> User | None:
        return self._rows().get(id)

    async def stamp_login(
        self,
        user_id: int,
        *,
        expected_hash: str,
        expected_token_version: int,
        last_logged_in: datetime,
        password_verified_at: datetime | None,
    ) -> bool:
        user = self._rows().get(user_id)
        if (
            user is None
            or not user.is_active
            or user.hashed_password != expected_hash
            or user.token_version != expected_token_version
        ):
            return False
        user.last_logged_in = last_logged_in
        if password_verified_at is not None:
            user.password_verified_at = password_verified_at
        return True

    async def bump_token_version_of_active(self, exclude_ids: set[int]) -> list[int]:
        bumped = [
            user
            for user in self._rows().values()
            if user.is_active and not user.is_systemuser and user.id not in exclude_ids
        ]
        for user in bumped:
            user.token_version += 1
        return sorted(user.id for user in bumped)

    async def remove_member_everywhere(self, member_id: int) -> list[int]:
        accounts = [u for u in self._rows().values() if member_id in u.member_ids]
        for account in accounts:
            account.member_ids = [m for m in account.member_ids if m != member_id]
        return sorted(account.id for account in accounts)


class FakePasskeyRemovals:
    """The part of IPasskeyRepository that ending an account's access uses.
    `held` is how many passkeys each user has."""

    def __init__(self, held: dict[int, int] | None = None) -> None:
        self.held = dict(held or {})

    async def delete_all_for_user(self, user_id: int) -> int:
        return self.held.pop(user_id, 0)


class FakeBoughtItemUsages:
    """IBoughtItemUsages that records the merge steps in the order they ran,
    for use cases whose tests do not look at the other modules' rows."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, int, int]] = []

    async def merge_lot_sources(self, source_id: int, target_id: int) -> None:
        self.calls.append(("lot_sources", source_id, target_id))

    async def merge_order_items(self, source_id: int, target_id: int) -> None:
        self.calls.append(("order_items", source_id, target_id))

    async def merge_demand_items(self, source_id: int, target_id: int) -> None:
        self.calls.append(("demand_items", source_id, target_id))

    async def merge_source_demands(self, source_id: int, target_id: int) -> None:
        self.calls.append(("source_demands", source_id, target_id))

    async def merge_substitutions(self, source_id: int, target_id: int) -> None:
        self.calls.append(("substitutions", source_id, target_id))

    async def merge_references(self, source_id: int, target_id: int) -> None:
        self.calls.append(("references", source_id, target_id))


class FakeMadeItemUsages:
    """IMadeItemUsages that records the merges it was asked for."""

    def __init__(self) -> None:
        self.calls: list[tuple[int, int]] = []

    async def merge_engineering_time(self, source_id: int, target_id: int) -> None:
        """Nothing to move: the unit tests hold no engineering time."""

    async def merge_lots_and_demands(self, source_id: int, target_id: int) -> None:
        self.calls.append((source_id, target_id))
