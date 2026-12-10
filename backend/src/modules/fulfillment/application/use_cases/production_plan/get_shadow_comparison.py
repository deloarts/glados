"""
Reads the latest shadow run for the KPI tab, with the scheduler mode, so the
tab can say whether runs are still recorded. Reading needs no permission
beyond being signed in, like the other production figures.
"""

from src.modules.fulfillment.application.dto.shadow_comparison_dto import ShadowComparisonResult
from src.modules.fulfillment.application.dto.shadow_comparison_dto import ShadowRunResult
from src.modules.fulfillment.domain.value_objects.plan_kind import PlanKind
from src.modules.fulfillment.ports.outbound.fulfillment_settings_repository import (
    IFulfillmentSettingsRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_plan_repository import (
    IProductionPlanRepository,
)


class GetShadowComparison:
    def __init__(
        self, plan_repo: IProductionPlanRepository, settings_repo: IFulfillmentSettingsRepository
    ) -> None:
        self._plans = plan_repo
        self._settings = settings_repo

    async def execute(self) -> ShadowComparisonResult:
        planning = await self._settings.get_planning()
        plan = await self._plans.get_latest(PlanKind.SHADOW)
        if plan is None or plan.score is None or plan.run_time_ms is None:
            return ShadowComparisonResult(mode=planning.scheduler_mode)
        return ShadowComparisonResult(
            mode=planning.scheduler_mode,
            latest=ShadowRunResult(
                created=plan.created,
                engine_version=plan.engine_version,
                run_time_ms=plan.run_time_ms,
                **{
                    key: plan.score.get(key)
                    for key in (
                        "trigger",
                        "orders",
                        "walk",
                        "engine",
                        "comparison",
                        "engine_with_people",
                        "comparison_with_people",
                        "violations",
                        "failure",
                        "failure_with_people",
                    )
                },
            ),
        )
