"""A fake Ark client: answers like Ark, records every call, and fails on request."""

from collections.abc import Sequence
from dataclasses import replace

from src.modules.platform.domain.entities.ark import ArkError
from src.modules.platform.domain.entities.ark import ArkStatus
from src.modules.platform.domain.entities.ark import Backup
from src.modules.platform.domain.entities.ark import BackupConfig
from src.modules.platform.domain.entities.ark import Cloud
from src.modules.platform.domain.entities.ark import CloudTest
from src.modules.platform.domain.entities.ark import Encryption
from src.modules.platform.domain.entities.ark import LastRestore
from src.modules.platform.domain.entities.ark import Pause
from src.modules.platform.domain.entities.ark import Problem
from src.modules.platform.domain.entities.ark import Run
from src.modules.platform.domain.entities.ark import StoredSource
from src.modules.platform.domain.entities.ark import StoredSources
from src.modules.platform.domain.entities.backup_sources import Source
from src.modules.platform.domain.entities.backup_sources import SourceCheck


def run(
    run_id: str = "2026-12-13T03:00:00Z", trigger: str = "manual", state: str = "queued"
) -> Run:
    return Run(
        id=run_id,
        trigger=trigger,
        state=state,
        phase=None,
        started=None,
        finished=None,
        error_code=None,
        error_message=None,
        files_total=None,
        files_new=None,
        dump_bytes=None,
        restore_test=None,
        cloud=None,
    )


NOT_PAUSED = Pause(paused=False, since=None, until=None, reason=None, run_in_progress=False)


class FakeArk:
    def __init__(self) -> None:
        self.calls: list[str] = []
        # Method name to the errors it raises, one per call, before it answers.
        self.errors: dict[str, list[ArkError]] = {}
        self.problems: list[Problem] = []
        self.generation = 0
        self.sources: list[Source] = []
        self.accepted: list[str] = []
        self.config = BackupConfig()
        self.paused = NOT_PAUSED
        # Answers of get_pause, one per call; the last one repeats.
        self.pause_answers: list[Pause] = []
        self.runs_started: list[str] = []
        self.revisions: list[str] = []
        self.last_restore: LastRestore | None = None
        self.configured = True
        self.last_run: Run | None = None
        self.last_success: str | None = None

    def fail(self, method: str, code: str, times: int = 1, status: int = 500) -> None:
        self.errors.setdefault(method, []).extend(
            ArkError(code, f"{code} from the fake", status) for _ in range(times)
        )

    def _enter(self, method: str) -> None:
        self.calls.append(method)
        queue = self.errors.get(method)
        if queue:
            raise queue.pop(0)

    async def status(self) -> ArkStatus:
        self._enter("status")
        return ArkStatus(
            ark_version="0.1.0",
            configured=self.configured,
            healthy=not self.problems,
            problems=list(self.problems),
            running=None,
            last_run=self.last_run,
            last_success=self.last_success,
            last_restore_test_finished=None,
            last_restore_test_ok=None,
            last_restore=self.last_restore,
            paused=self.paused,
            sources_confirmed=None,
            next_run="2026-12-14T03:00:00Z",
            encryption=Encryption(enabled=False, recipient=None),
            cloud=Cloud(enabled=False, endpoint=None, bucket=None, prefix=None, lock_days=None),
        )

    async def put_sources(self, generation: int, sources: Sequence[Source]) -> list[SourceCheck]:
        self._enter("put_sources")
        if generation < self.generation or (
            generation == self.generation and list(sources) != self.sources
        ):
            raise ArkError("stale_generation", "stale", 409)
        self.generation = generation
        self.sources = list(sources)
        return [SourceCheck(id=source.id, reachable=True, error=None) for source in sources]

    async def get_sources(self) -> StoredSources:
        self._enter("get_sources")
        return StoredSources(
            generation=self.generation,
            received=None,
            confirmed=None,
            accept_shrink=[],
            sources=[
                StoredSource(id=s.id, kind=s.kind, reachable=True, error=None, checked=None)
                for s in self.sources
            ],
        )

    async def accept_shrink(self, source_id: str) -> None:
        self._enter("accept_shrink")
        if source_id not in {source.id for source in self.sources}:
            raise ArkError("not_found", "no such source", 404)
        self.accepted.append(source_id)

    async def get_config(self) -> BackupConfig:
        self._enter("get_config")
        return self.config

    async def put_config(self, config: BackupConfig) -> BackupConfig:
        self._enter("put_config")
        self.config = config
        return config

    async def start_run(self, trigger: str) -> Run:
        self._enter("start_run")
        self.runs_started.append(trigger)
        return run(trigger=trigger)

    async def get_run(self, run_id: str) -> Run:
        self._enter("get_run")
        return run(run_id, state="running")

    async def runs(self, limit: int) -> list[Run]:
        self._enter("runs")
        return [run(state="succeeded")]

    async def backups(self) -> list[Backup]:
        self._enter("backups")
        return [
            Backup(
                id="2026-12-13T03:00:00Z",
                trigger="scheduled",
                created="2026-12-13T03:04:00Z",
                revision=None,
                dump_bytes=1024,
                encrypted=False,
                files=3,
                restore_tested=True,
                verified=False,
                in_cloud=False,
            )
        ]

    async def pre_migration(self, revision: str) -> Run:
        self._enter("pre_migration")
        self.revisions.append(revision)
        return replace(run(trigger="pre-migration"), state="succeeded")

    async def pause(self, minutes: int, reason: str) -> Pause:
        self._enter("pause")
        self.paused = Pause(
            paused=True, since=None, until=None, reason=reason, run_in_progress=False
        )
        return self.paused

    async def get_pause(self) -> Pause:
        self._enter("get_pause")
        if self.pause_answers:
            answer = self.pause_answers[0]
            if len(self.pause_answers) > 1:
                self.pause_answers.pop(0)
            return answer
        return self.paused

    async def end_pause(self) -> None:
        self._enter("end_pause")
        self.paused = NOT_PAUSED

    async def test_cloud(self) -> CloudTest:
        self._enter("test_cloud")
        return CloudTest(ok=False, code="cloud_disabled", message="No cloud tier")
