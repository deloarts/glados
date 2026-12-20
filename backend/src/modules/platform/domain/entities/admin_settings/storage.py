"""
Domain entity for the file storage and backup settings singleton, and the
storage connection the admin area shows read-only.
"""

from dataclasses import dataclass

from src.modules.platform.domain.value_objects.storage_provider import StorageProvider
from src.shared_kernel.domain.entities.base import Entity


@dataclass
class AdminStorageSettings(Entity):
    """File storage and backup configuration. The connection to the
    provider is not part of it: it comes from the env (StorageConnection)."""

    provider: StorageProvider
    enabled: bool
    backup_enabled: bool
    backup_path: str | None
    backup_cron: str | None  # cron expression, e.g. "0 2 * * *"
    backup_retention_count: int  # how many backup archives to keep
    # CheckDiskSpace warns (mail.alert_recipients) once "/" or backup_path
    # reaches this percent full. 0 = disabled.
    # Carries a dataclass default (same reasoning as
    # AdminProductionSettings.require_source_item_approval's own default)
    # so the half-dozen existing test doubles that build AdminStorageSettings
    # by hand don't all need to learn about a field they have no opinion on.
    disk_warning_percent: int = 90


@dataclass(frozen=True)
class StorageConnection:
    """The storage connection from the env, without the secret, for the
    admin area to show read-only."""

    local_dir: str
    endpoint_url: str | None
    bucket: str
    region: str
    access_key: str | None
    secret_configured: bool
