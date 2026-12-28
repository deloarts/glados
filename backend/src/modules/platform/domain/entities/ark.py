"""
What Glados knows of Ark, the backup sidecar: its state, runs, backups and
settings.

These mirror the parts of Ark's API (`docs/interface.md` in Ark's
repository) that the admin area shows and that the storage move and the
alerts act on. Ark keeps the backups; Glados only reports where its files
are, asks for runs and shows the result.
"""

from dataclasses import dataclass
from dataclasses import field

from src.shared_kernel.domain.value_objects.value_enum import StrValueEnum


class ArkRunTrigger(StrValueEnum):
    """The runs an admin may start from the admin area."""

    MANUAL = "manual"
    RESTORE_TEST = "restore-test"
    VERIFY = "verify"


class ArkError(Exception):
    """Ark answered an error, or did not answer.

    `code` is Ark's error code (`unreachable` when it did not answer) and
    `message` its text, which Ark keeps free of secrets.
    """

    def __init__(self, code: str, message: str, status: int = 0) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message
        self.status = status


@dataclass(frozen=True, slots=True)
class Problem:
    code: str
    severity: str
    message: str

    @property
    def is_error(self) -> bool:
        return self.severity == "error"


@dataclass(frozen=True, slots=True)
class RunIssue:
    code: str
    message: str
    source: str | None


@dataclass(frozen=True, slots=True)
class RunProgress:
    source: str | None
    files_done: int | None
    files_total: int | None
    bytes_done: int | None
    bytes_total: int | None
    estimate: bool


@dataclass(frozen=True, slots=True)
class Run:
    id: str
    trigger: str
    state: str
    phase: str | None
    started: str | None
    finished: str | None
    error_code: str | None
    error_message: str | None
    files_total: int | None
    files_new: int | None
    dump_bytes: int | None
    restore_test: str | None
    cloud: str | None
    issues: list[RunIssue] = field(default_factory=list)
    progress: RunProgress | None = None

    @property
    def active(self) -> bool:
        return self.state in {"queued", "running"}


@dataclass(frozen=True, slots=True)
class Backup:
    id: str
    trigger: str
    created: str | None
    revision: str | None
    dump_bytes: int | None
    encrypted: bool
    files: int | None
    restore_tested: bool
    verified: bool
    in_cloud: bool


@dataclass(frozen=True, slots=True)
class Pause:
    paused: bool
    since: str | None
    until: str | None
    reason: str | None
    run_in_progress: bool


@dataclass(frozen=True, slots=True)
class LastRestore:
    backup: str | None
    state: str | None
    started: str | None
    finished: str | None
    error_message: str | None


@dataclass(frozen=True, slots=True)
class Encryption:
    enabled: bool
    recipient: str | None


@dataclass(frozen=True, slots=True)
class Cloud:
    enabled: bool
    endpoint: str | None
    bucket: str | None
    prefix: str | None
    lock_days: int | None


@dataclass(frozen=True, slots=True)
class ArkStatus:
    ark_version: str | None
    configured: bool
    healthy: bool
    problems: list[Problem]
    running: Run | None
    last_run: Run | None
    last_success: str | None
    last_restore_test_finished: str | None
    last_restore_test_ok: bool | None
    last_restore: LastRestore | None
    paused: Pause
    sources_confirmed: str | None
    next_run: str | None
    encryption: Encryption
    cloud: Cloud


@dataclass(frozen=True, slots=True)
class BackupConfig:
    """The settings Ark takes from the app; the ranges are Ark's."""

    hour_utc: int = 3
    keep_days: int = 14
    keep_min: int = 7
    pre_migration_revisions: int = 5
    restore_weekday: int = 7


# The states of a restore whose database is in place, so the settings it
# brought back count.
RESTORED_STATES = frozenset({"awaiting_app_start", "completed"})


@dataclass(frozen=True, slots=True)
class MirroredConfig:
    """The copy of Ark's settings in the database, and the restore it was
    last sent to Ark after (`LastRestore.started`), if any."""

    config: BackupConfig
    restore_seen: str | None


@dataclass(frozen=True, slots=True)
class StoredSource:
    id: str
    kind: str
    reachable: bool | None
    error: str | None
    checked: str | None


@dataclass(frozen=True, slots=True)
class StoredSources:
    """The source list Ark holds, without secrets."""

    generation: int
    received: str | None
    confirmed: str | None
    accept_shrink: list[str]
    sources: list[StoredSource]


@dataclass(frozen=True, slots=True)
class CloudTest:
    ok: bool
    code: str | None
    message: str | None
