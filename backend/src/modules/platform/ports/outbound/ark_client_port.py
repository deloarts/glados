"""The port to Ark, the backup sidecar, over its HTTP API."""

from collections.abc import Sequence
from typing import Protocol

from src.modules.platform.domain.entities.ark import ArkStatus
from src.modules.platform.domain.entities.ark import Backup
from src.modules.platform.domain.entities.ark import BackupConfig
from src.modules.platform.domain.entities.ark import CloudTest
from src.modules.platform.domain.entities.ark import Pause
from src.modules.platform.domain.entities.ark import Run
from src.modules.platform.domain.entities.ark import StoredSources
from src.modules.platform.domain.entities.backup_sources import Source
from src.modules.platform.domain.entities.backup_sources import SourceCheck


class IArkClient(Protocol):
    """Every call raises `ArkError`: Ark's error code and message, or
    `unreachable`."""

    async def status(self) -> ArkStatus: ...

    async def put_sources(
        self, generation: int, sources: Sequence[Source]
    ) -> list[SourceCheck]: ...

    async def get_sources(self) -> StoredSources: ...

    async def accept_shrink(self, source_id: str) -> None: ...

    async def get_config(self) -> BackupConfig: ...

    async def put_config(self, config: BackupConfig) -> BackupConfig: ...

    async def start_run(self, trigger: str) -> Run: ...

    async def get_run(self, run_id: str) -> Run: ...

    async def runs(self, limit: int) -> list[Run]: ...

    async def backups(self) -> list[Backup]: ...

    async def pre_migration(self, revision: str) -> Run:
        """Waits for the dump, which may take many minutes; raises with the
        run's error."""
        ...

    async def pause(self, minutes: int, reason: str) -> Pause: ...

    async def get_pause(self) -> Pause: ...

    async def end_pause(self) -> None: ...

    async def test_cloud(self) -> CloudTest: ...
