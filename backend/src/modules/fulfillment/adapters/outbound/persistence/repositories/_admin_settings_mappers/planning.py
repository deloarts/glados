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
    }
