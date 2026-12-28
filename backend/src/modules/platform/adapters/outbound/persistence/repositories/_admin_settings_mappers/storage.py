"""
Row mapping for the admin_storage_settings singleton. Converts the ORM row to
the domain entity and the entity to the column dict
SqlAlchemyAdminSettingsRepository upserts. The connection to the provider
is not stored, it comes from the env.
"""

from typing import Any

from src.modules.platform.adapters.outbound.persistence.models.admin_settings_model.storage import (
    AdminStorageSettingsOrmModel,
)
from src.modules.platform.domain.entities.admin_settings.storage import AdminStorageSettings
from src.modules.platform.domain.value_objects.storage_provider import StorageProvider


def to_entity(o: AdminStorageSettingsOrmModel) -> AdminStorageSettings:
    return AdminStorageSettings(
        id=o.id,
        public_id=o.public_id,
        provider=StorageProvider(o.provider),
        enabled=o.enabled,
        disk_warning_percent=o.disk_warning_percent,
    )


def to_dict(s: AdminStorageSettings) -> dict[str, Any]:
    return {
        "provider": s.provider,
        "enabled": s.enabled,
        "disk_warning_percent": s.disk_warning_percent,
    }
