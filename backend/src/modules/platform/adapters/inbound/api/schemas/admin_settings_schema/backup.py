"""
Request schemas of the backups through Ark. The ranges are Ark's own, checked
here as well so the settings page gets a field error.
"""

from pydantic import BaseModel
from pydantic import Field

from src.modules.platform.domain.entities.ark import ArkRunTrigger


class UpdateBackupConfigRequest(BaseModel):
    hour_utc: int = Field(ge=0, le=23)
    keep_days: int = Field(ge=3, le=3650)
    keep_min: int = Field(ge=3, le=365)
    pre_migration_revisions: int = Field(ge=1, le=100)
    restore_weekday: int = Field(ge=1, le=7)


class StartBackupRunRequest(BaseModel):
    trigger: ArkRunTrigger
