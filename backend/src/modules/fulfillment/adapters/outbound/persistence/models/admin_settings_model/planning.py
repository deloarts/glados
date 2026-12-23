"""
ORM model for the admin_planning_settings singleton table.
"""

from datetime import datetime
from datetime import time

from sqlalchemy import Boolean
from sqlalchemy import DateTime
from sqlalchemy import Integer
from sqlalchemy import String
from sqlalchemy import Time
from sqlalchemy import func
from sqlalchemy import text
from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column

from src.modules.fulfillment.domain.entities.admin_settings.planning import (
    DEFAULT_BUFFER_MARGIN_WORKING_DAYS,
)
from src.modules.fulfillment.domain.entities.admin_settings.planning import (
    DEFAULT_COMMIT_HORIZON_WORKING_DAYS,
)
from src.modules.fulfillment.domain.entities.admin_settings.planning import (
    DEFAULT_COMMIT_STALE_WORKING_DAYS,
)
from src.modules.fulfillment.domain.entities.admin_settings.planning import (
    DEFAULT_DISPATCH_TOLERANCE,
)
from src.modules.fulfillment.domain.entities.admin_settings.planning import (
    DEFAULT_ENGINE_TIME_BUDGET_SECONDS,
)
from src.modules.fulfillment.domain.entities.admin_settings.planning import (
    DEFAULT_LEARNING_ANCHOR_WEIGHT,
)
from src.modules.fulfillment.domain.entities.admin_settings.planning import (
    DEFAULT_LEARNING_HALF_LIFE_DAYS,
)
from src.modules.fulfillment.domain.entities.admin_settings.planning import (
    DEFAULT_LEARNING_MIN_SAMPLES,
)
from src.modules.fulfillment.domain.entities.admin_settings.planning import (
    DEFAULT_LEARNING_REVISION_THRESHOLD,
)
from src.modules.fulfillment.domain.entities.admin_settings.planning import (
    DEFAULT_MATERIAL_LEAD_DAYS,
)
from src.modules.fulfillment.domain.entities.admin_settings.planning import (
    DEFAULT_PLAN_RETENTION_DAYS,
)
from src.modules.fulfillment.domain.entities.admin_settings.planning import (
    DEFAULT_PROMISE_HYSTERESIS_MINUTES,
)
from src.modules.platform.adapters.outbound.persistence.models.base import Base
from src.modules.platform.adapters.outbound.persistence.models.percent_type import PercentType


class AdminPlanningSettingsOrmModel(Base):
    __tablename__ = "admin_planning_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    commit_horizon_working_days: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=str(DEFAULT_COMMIT_HORIZON_WORKING_DAYS)
    )
    plan_retention_days: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=str(DEFAULT_PLAN_RETENTION_DAYS)
    )
    # The moment the row was created, so bookings from before the planning
    # features existed are not judged by them.
    booking_quality_since: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    buffer_margin_working_days: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=str(DEFAULT_BUFFER_MARGIN_WORKING_DAYS)
    )
    promise_hysteresis_minutes: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=str(DEFAULT_PROMISE_HYSTERESIS_MINUTES)
    )
    default_material_lead_days: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=str(DEFAULT_MATERIAL_LEAD_DAYS)
    )
    digest_mail_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    digest_time: Mapped[time] = mapped_column(
        Time, nullable=False, server_default=text("'06:00:00'")
    )
    # LearningMode
    learning_mode: Mapped[str] = mapped_column(String, nullable=False, server_default="show_only")
    learning_anchor_weight: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=str(DEFAULT_LEARNING_ANCHOR_WEIGHT)
    )
    learning_half_life_days: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=str(DEFAULT_LEARNING_HALF_LIFE_DAYS)
    )
    learning_revision_threshold: Mapped[float] = mapped_column(
        PercentType, nullable=False, server_default=str(DEFAULT_LEARNING_REVISION_THRESHOLD)
    )
    learning_min_samples: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=str(DEFAULT_LEARNING_MIN_SAMPLES)
    )
    engine_time_budget_seconds: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=str(DEFAULT_ENGINE_TIME_BUDGET_SECONDS)
    )
    plan_with_people: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    commit_stale_working_days: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=str(DEFAULT_COMMIT_STALE_WORKING_DAYS)
    )
    dispatch_tolerance: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=str(DEFAULT_DISPATCH_TOLERANCE)
    )
    # ReleaseMode
    release_mode: Mapped[str] = mapped_column(String, nullable=False, server_default="automatic")
