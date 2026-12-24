"""
Maps the planning settings entity to its result DTO.
"""

from src.modules.fulfillment.application.dto.admin_settings_dto.planning import (
    AdminPlanningSettingsResult,
)
from src.modules.fulfillment.domain.entities.admin_settings.planning import AdminPlanningSettings


class PlanningSettingsMapper:
    @staticmethod
    def planning_to_result(e: AdminPlanningSettings) -> AdminPlanningSettingsResult:
        return AdminPlanningSettingsResult(
            id=e.id,
            public_id=e.public_id,
            commit_horizon_working_days=e.commit_horizon_working_days,
            plan_retention_days=e.plan_retention_days,
            booking_quality_since=e.booking_quality_since,
            buffer_margin_working_days=e.buffer_margin_working_days,
            promise_hysteresis_minutes=e.promise_hysteresis_minutes,
            default_material_lead_days=e.default_material_lead_days,
            digest_mail_enabled=e.digest_mail_enabled,
            digest_time=e.digest_time,
            learning_mode=e.learning_mode,
            learning_anchor_weight=e.learning_anchor_weight,
            learning_half_life_days=e.learning_half_life_days,
            learning_revision_threshold=e.learning_revision_threshold,
            learning_min_samples=e.learning_min_samples,
            engine_time_budget_seconds=e.engine_time_budget_seconds,
            plan_with_people=e.plan_with_people,
            commit_stale_working_days=e.commit_stale_working_days,
            dispatch_tolerance=e.dispatch_tolerance,
            release_mode=e.release_mode,
        )
