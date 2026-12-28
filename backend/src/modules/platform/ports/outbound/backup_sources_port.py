"""Where Ark's source list comes from, where its generation is kept, and the
record and delivery of backup alerts."""

from collections.abc import Collection
from contextlib import AbstractAsyncContextManager
from typing import Protocol

from src.modules.platform.domain.entities.ark import BackupConfig
from src.modules.platform.domain.entities.ark import MirroredConfig
from src.modules.platform.domain.entities.ark import Problem
from src.modules.platform.domain.entities.backup_sources import Source
from src.modules.platform.domain.services.backup_alerts import AlertBox


class ISourceProvider(Protocol):
    async def sources(self) -> list[Source]:
        """The database and every place that holds files now."""
        ...


class ISourceGeneration(Protocol):
    """The generation of the list and the fingerprint it was sent for, kept
    with the data.

    Each method runs in its own transaction and locks the stored value, so
    processes that send at the same time agree on one number.
    """

    async def bump_if_changed(self, fingerprint: str) -> int:
        """The generation for a list with `fingerprint`: the stored one, or
        one more."""
        ...

    async def raise_to(self, generation: int, fingerprint: str) -> int:
        """Stores at least `generation` for `fingerprint` and returns what is
        stored."""
        ...


class IAlertLog(Protocol):
    def locked(self) -> AbstractAsyncContextManager[AlertBox]:
        """The stored record, locked; what the box holds on a clean exit is
        stored."""
        ...


class IAlertNotifier(Protocol):
    async def notify(self, problems: list[Problem], new: Collection[str]) -> None:
        """Mails the problems to the alert recipients. Raises only
        AlertNotSentError, when the mail reached none of them. Mail that is
        switched off or has no recipient counts as sent."""
        ...


class IBackupConfigMirror(Protocol):
    """A copy of Ark's settings in the database, so a restore
    on a new server brings back the schedule and retention the admin chose."""

    async def save(self, config: BackupConfig) -> None:
        """Stores the copy; the request adapter in the caller's transaction,
        the one of the background loop in a transaction of its own. The
        restore mark stays as it is."""
        ...

    async def stored(self) -> MirroredConfig | None:
        """The copy and its restore mark, or None before the first copy."""
        ...

    async def mark_restore(self, restore: str) -> None:
        """Records that the copy was sent to Ark after the restore that
        started at `restore`, so it is sent only once."""
        ...
