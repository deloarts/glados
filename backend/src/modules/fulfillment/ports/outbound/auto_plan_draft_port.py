"""
Where an Auto-Plan draft waits for its review. One draft per user, kept as
an opaque text for a limited time; a newer draft replaces the older one.
"""

from typing import Protocol


class IAutoPlanDraftStore(Protocol):
    async def save(self, user_id: int, payload: str, ttl_seconds: int) -> None:
        """Keeps the user's draft for `ttl_seconds`, replacing any earlier one."""
        ...

    async def load(self, user_id: int) -> str | None:
        """The user's draft, None when there is none or it expired."""
        ...

    async def delete(self, user_id: int) -> None:
        """Drops the user's draft, if any."""
        ...
