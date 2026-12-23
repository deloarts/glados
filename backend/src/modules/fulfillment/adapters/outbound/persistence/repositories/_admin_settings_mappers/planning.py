"""
Row mapping for the admin_planning_settings singleton. Converts the ORM row
to the domain entity and the entity to the column dict the repository
upserts.
"""

from typing import Any

from src.modules.fulfillment.adapters.outbound.persistence.models.admin_settings_model.planning import (
    AdminPlanningSettingsOrmModel,
)
from src.modules.fulfillment.domain.entities.admin_settings.planning import AdminPlanningSettings
from src.modules.fulfillment.domain.value_objects.learning import LearningMode
from src.modules.fulfillment.domain.value_objects.release_mode import ReleaseMode


def to_entity(o: AdminPlanningSettingsOrmModel) -> AdminPlanningSettings:
    return AdminPlanningSettings(
        id=o.id,
        public_id=o.public_id,
        commit_horizon_working_days=o.commit_horizon_working_days,
        plan_retention_days=o.plan_retention_days,
        booking_quality_since=o.booking_quality_since,
        buffer_margin_working_days=o.buffer_margin_working_days,
        promise_hysteresis_minutes=o.promise_hysteresis_minutes,
        default_material_lead_days=o.default_material_lead_days,
        digest_mail_enabled=o.digest_mail_enabled,
        digest_time=o.digest_time,
        learning_mode=LearningMode(o.learning_mode),
        learning_anchor_weight=o.learning_anchor_weight,
        learning_half_life_days=o.learning_half_life_days,
        learning_revision_threshold=o.learning_revision_threshold,
        learning_min_samples=o.learning_min_samples,
        engine_time_budget_seconds=o.engine_time_budget_seconds,
        plan_with_people=o.plan_with_people,
        commit_stale_working_days=o.commit_stale_working_days,
        dispatch_tolerance=o.dispatch_tolerance,
        release_mode=ReleaseMode(o.release_mode),
    )


def to_dict(s: AdminPlanningSettings) -> dict[str, Any]:
    return {
        "commit_horizon_working_days": s.commit_horizon_working_days,
        "plan_retention_days": s.plan_retention_days,
        "booking_quality_since": s.booking_quality_since,
        "buffer_margin_working_days": s.buffer_margin_working_days,
        "promise_hysteresis_minutes": s.promise_hysteresis_minutes,
        "default_material_lead_days": s.default_material_lead_days,
        "digest_mail_enabled": s.digest_mail_enabled,
        "digest_time": s.digest_time,
        "learning_mode": s.learning_mode.value,
        "learning_anchor_weight": s.learning_anchor_weight,
        "learning_half_life_days": s.learning_half_life_days,
        "learning_revision_threshold": s.learning_revision_threshold,
        "learning_min_samples": s.learning_min_samples,
        "engine_time_budget_seconds": s.engine_time_budget_seconds,
        "plan_with_people": s.plan_with_people,
        "commit_stale_working_days": s.commit_stale_working_days,
        "dispatch_tolerance": s.dispatch_tolerance,
        "release_mode": s.release_mode.value,
    }
