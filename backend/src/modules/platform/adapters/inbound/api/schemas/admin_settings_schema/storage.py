"""
HTTP request and response schemas for the file storage settings and the
storage migration.
"""

from pydantic import BaseModel
from pydantic import ConfigDict
from pydantic import Field

from src.modules.platform.adapters.inbound.api.schemas.base import EntityResponse
from src.modules.platform.adapters.inbound.api.schemas.base import ResponseModel
from src.modules.platform.domain.value_objects.storage_provider import StorageProvider


class UpdateStorageSettingsRequest(BaseModel):
    """The connection to the provider is not part of the request: it comes
    from the env and is shown read-only in `connection` of the response."""

    provider: StorageProvider
    enabled: bool
    # CheckDiskSpace's warning threshold, percent full on "/". 0 = disabled.
    # Mirrored on UpdateStorageSettingsCommand per the package's docstring.
    disk_warning_percent: int = Field(default=90, ge=0, le=100)


class StorageConnectionResponse(ResponseModel):
    """The storage connection from the env, shown read-only; never the
    secret, only whether one is set."""

    local_dir: str
    endpoint_url: str | None
    bucket: str
    region: str
    access_key: str | None
    secret_configured: bool

    model_config = ConfigDict(from_attributes=True)


class AdminStorageSettingsResponse(EntityResponse):
    provider: StorageProvider
    enabled: bool
    connection: StorageConnectionResponse
    disk_warning_percent: int


class StorageMigrationResponse(ResponseModel):
    migrated_count: int
    failed_count: int
    errors: list[str]
    committed: bool


class StorageMigrationRunResponse(ResponseModel):
    """The running migration, built from the run registry's RunState.
    `current`/`total`/`detail` are the progress the runner's own stream
    carries, refreshed every heartbeat; `detail` is the key being copied."""

    user_name: str
    started_at: str
    current: int | None
    total: int | None
    detail: str | None

    model_config = ConfigDict(from_attributes=True)


class StorageMigrationStatusResponse(ResponseModel):
    """GET /storage/migrate/status, how a reloaded page or a client that lost
    its stream finds a migration that is still running."""

    running: bool
    run: StorageMigrationRunResponse | None
