"""
Commands and results of the backups through Ark. Times are Ark's ISO 8601
strings, passed on as they are. The results are read from the domain entities
of the same shape and never carry a secret, because Ark never returns one.
"""

from pydantic import BaseModel
from pydantic import ConfigDict
from pydantic import Field

from src.modules.platform.application.dto.base import ResultModel


class UpdateBackupConfigCommand(BaseModel):
    hour_utc: int
    keep_days: int
    keep_min: int
    pre_migration_revisions: int
    restore_weekday: int


class _ArkResult(ResultModel):
    model_config = ConfigDict(from_attributes=True)


class ArkProblemResult(_ArkResult):
    code: str
    severity: str
    message: str


class ArkRunIssueResult(_ArkResult):
    code: str
    message: str
    source: str | None


class ArkRunProgressResult(_ArkResult):
    source: str | None
    files_done: int | None
    files_total: int | None
    bytes_done: int | None
    bytes_total: int | None
    estimate: bool


class ArkRunResult(_ArkResult):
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
    issues: list[ArkRunIssueResult]
    progress: ArkRunProgressResult | None


class ArkBackupResult(_ArkResult):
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


class ArkPauseResult(_ArkResult):
    paused: bool
    since: str | None
    until: str | None
    reason: str | None
    run_in_progress: bool


class ArkLastRestoreResult(_ArkResult):
    backup: str | None
    state: str | None
    started: str | None
    finished: str | None
    error_message: str | None


class ArkEncryptionResult(_ArkResult):
    enabled: bool
    recipient: str | None


class ArkCloudResult(_ArkResult):
    enabled: bool
    endpoint: str | None
    bucket: str | None
    prefix: str | None
    lock_days: int | None


class ArkStatusResult(_ArkResult):
    ark_version: str | None
    configured: bool
    healthy: bool
    problems: list[ArkProblemResult]
    running: ArkRunResult | None
    last_run: ArkRunResult | None
    last_success: str | None
    last_restore_test_finished: str | None
    last_restore_test_ok: bool | None
    last_restore: ArkLastRestoreResult | None
    paused: ArkPauseResult
    sources_confirmed: str | None
    next_run: str | None
    encryption: ArkEncryptionResult
    cloud: ArkCloudResult


class BackupConfigResult(_ArkResult):
    hour_utc: int
    keep_days: int
    keep_min: int
    pre_migration_revisions: int
    restore_weekday: int


class ArkSourceResult(_ArkResult):
    id: str
    kind: str
    reachable: bool | None
    error: str | None
    checked: str | None


class ArkSourcesResult(_ArkResult):
    generation: int
    received: str | None
    confirmed: str | None
    accept_shrink: list[str]
    sources: list[ArkSourceResult]


class BackupOverviewResult(ResultModel):
    """Everything the backup part of the settings shows; only `enabled` while
    Ark is not set up."""

    enabled: bool
    status: ArkStatusResult | None = None
    config: BackupConfigResult | None = None
    sources: ArkSourcesResult | None = None
    runs: list[ArkRunResult] = Field(default_factory=list)
    backups: list[ArkBackupResult] = Field(default_factory=list)


class ArkCloudTestResult(_ArkResult):
    ok: bool
    code: str | None
    message: str | None
