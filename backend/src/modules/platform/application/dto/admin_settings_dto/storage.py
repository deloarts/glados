"""
Commands and results for the file storage settings and the storage migration.
"""

from collections.abc import Callable
from dataclasses import dataclass

from pydantic import BaseModel
from pydantic import Field

from src.modules.platform.application.dto.base import ResultBase
from src.modules.platform.domain.value_objects.storage_provider import StorageProvider


class UpdateStorageSettingsCommand(BaseModel):
    """The storage settings an admin may change. The connection to the
    provider is not among them: it comes from the env. `provider` must equal
    the current one while switches are frozen."""

    provider: StorageProvider
    enabled: bool
    # CheckDiskSpace's warning threshold, percent full on "/". 0 = disabled.
    disk_warning_percent: int = Field(default=90, ge=0, le=100)


class StorageConnectionResult(BaseModel):
    """The storage connection from the env, shown read-only; never the
    secret, only whether one is set."""

    local_dir: str
    endpoint_url: str | None
    bucket: str
    region: str
    access_key: str | None
    secret_configured: bool


class AdminStorageSettingsResult(ResultBase):
    provider: StorageProvider
    enabled: bool
    connection: StorageConnectionResult
    disk_warning_percent: int


class StorageMigrationResult(BaseModel):
    migrated_count: int
    failed_count: int
    errors: list[str]
    committed: bool  # True if new settings were saved to DB


@dataclass
class StorageMigrationProgress:
    """Sent before each object is copied: `current` is its 1-based position
    among the `total` objects found on the source provider."""

    current: int
    total: int
    key: str


StorageMigrationProgressCallback = Callable[[StorageMigrationProgress], None]
