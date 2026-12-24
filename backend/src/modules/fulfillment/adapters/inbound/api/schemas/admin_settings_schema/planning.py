"""
HTTP request and response schemas for the planning settings.
"""

from datetime import datetime
from datetime import time

from pydantic import BaseModel
from pydantic import Field

from src.modules.fulfillment.domain.entities.admin_settings.planning import (
    MAX_BUFFER_MARGIN_WORKING_DAYS,
)
from src.modules.fulfillment.domain.entities.admin_settings.planning import (
    MAX_COMMIT_HORIZON_WORKING_DAYS,
)
from src.modules.fulfillment.domain.entities.admin_settings.planning import (
    MAX_COMMIT_STALE_WORKING_DAYS,
)
from src.modules.fulfillment.domain.entities.admin_settings.planning import MAX_DISPATCH_TOLERANCE
from src.modules.fulfillment.domain.entities.admin_settings.planning import (
    MAX_ENGINE_TIME_BUDGET_SECONDS,
)
from src.modules.fulfillment.domain.entities.admin_settings.planning import (
    MAX_LEARNING_ANCHOR_WEIGHT,
)
from src.modules.fulfillment.domain.entities.admin_settings.planning import (
    MAX_LEARNING_HALF_LIFE_DAYS,
)
from src.modules.fulfillment.domain.entities.admin_settings.planning import MAX_LEARNING_MIN_SAMPLES
from src.modules.fulfillment.domain.entities.admin_settings.planning import MAX_MATERIAL_LEAD_DAYS
from src.modules.fulfillment.domain.entities.admin_settings.planning import MAX_PLAN_RETENTION_DAYS
from src.modules.fulfillment.domain.entities.admin_settings.planning import (
    MAX_PROMISE_HYSTERESIS_MINUTES,
)
from src.modules.fulfillment.domain.entities.admin_settings.planning import (
    MIN_ENGINE_TIME_BUDGET_SECONDS,
)
from src.modules.fulfillment.domain.entities.admin_settings.planning import (
    MIN_LEARNING_HALF_LIFE_DAYS,
)
from src.modules.fulfillment.domain.entities.admin_settings.planning import MIN_PLAN_RETENTION_DAYS
from src.modules.fulfillment.domain.value_objects.learning import LearningMode
from src.modules.fulfillment.domain.value_objects.release_mode import ReleaseMode
from src.modules.platform.adapters.inbound.api.schemas.base import EntityResponse


class UpdatePlanningSettingsRequest(BaseModel):
    commit_horizon_working_days: int | None = Field(
        default=None, ge=1, le=MAX_COMMIT_HORIZON_WORKING_DAYS
    )
    plan_retention_days: int | None = Field(
        default=None, ge=MIN_PLAN_RETENTION_DAYS, le=MAX_PLAN_RETENTION_DAYS
    )
    buffer_margin_working_days: int | None = Field(
        default=None, ge=0, le=MAX_BUFFER_MARGIN_WORKING_DAYS
    )
    promise_hysteresis_minutes: int | None = Field(
        default=None, ge=0, le=MAX_PROMISE_HYSTERESIS_MINUTES
    )
    default_material_lead_days: int | None = Field(default=None, ge=0, le=MAX_MATERIAL_LEAD_DAYS)
    digest_mail_enabled: bool | None = None
    digest_time: time | None = None
    learning_mode: LearningMode | None = None
    learning_anchor_weight: int | None = Field(default=None, ge=0, le=MAX_LEARNING_ANCHOR_WEIGHT)
    learning_half_life_days: int | None = Field(
        default=None, ge=MIN_LEARNING_HALF_LIFE_DAYS, le=MAX_LEARNING_HALF_LIFE_DAYS
    )
    learning_revision_threshold: float | None = Field(default=None, ge=0, le=100)
    learning_min_samples: int | None = Field(default=None, ge=1, le=MAX_LEARNING_MIN_SAMPLES)
    engine_time_budget_seconds: int | None = Field(
        default=None, ge=MIN_ENGINE_TIME_BUDGET_SECONDS, le=MAX_ENGINE_TIME_BUDGET_SECONDS
    )
    plan_with_people: bool | None = None
    commit_stale_working_days: int | None = Field(
        default=None, ge=1, le=MAX_COMMIT_STALE_WORKING_DAYS
    )
    dispatch_tolerance: int | None = Field(default=None, ge=1, le=MAX_DISPATCH_TOLERANCE)
    release_mode: ReleaseMode | None = None


class AdminPlanningSettingsResponse(EntityResponse):
    commit_horizon_working_days: int
    plan_retention_days: int
    booking_quality_since: datetime
    buffer_margin_working_days: int
    promise_hysteresis_minutes: int
    default_material_lead_days: int
    digest_mail_enabled: bool
    digest_time: time
    learning_mode: LearningMode
    learning_anchor_weight: int
    learning_half_life_days: int
    learning_revision_threshold: float
    learning_min_samples: int
    engine_time_budget_seconds: int
    plan_with_people: bool
    commit_stale_working_days: int
    dispatch_tolerance: int
    release_mode: ReleaseMode
