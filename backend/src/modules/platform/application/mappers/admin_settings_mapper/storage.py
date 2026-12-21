"""
Maps the file storage settings entity and the env connection to the result
DTO. The connection never carries the secret, only whether one is set.
"""

from src.modules.platform.application.dto.admin_settings_dto.storage import (
    AdminStorageSettingsResult,
)
from src.modules.platform.application.dto.admin_settings_dto.storage import StorageConnectionResult
from src.modules.platform.domain.entities.admin_settings.storage import AdminStorageSettings
from src.modules.platform.domain.entities.admin_settings.storage import StorageConnection


class StorageSettingsMapper:
    @staticmethod
    def storage_to_result(
        e: AdminStorageSettings, connection: StorageConnection
    ) -> AdminStorageSettingsResult:
        return AdminStorageSettingsResult(
            id=e.id,
            public_id=e.public_id,
            provider=e.provider,
            enabled=e.enabled,
            connection=StorageConnectionResult(
                local_dir=connection.local_dir,
                endpoint_url=connection.endpoint_url,
                bucket=connection.bucket,
                region=connection.region,
                access_key=connection.access_key,
                secret_configured=connection.secret_configured,
            ),
            backup_enabled=e.backup_enabled,
            backup_path=e.backup_path,
            backup_cron=e.backup_cron,
            backup_retention_count=e.backup_retention_count,
            disk_warning_percent=e.disk_warning_percent,
        )
