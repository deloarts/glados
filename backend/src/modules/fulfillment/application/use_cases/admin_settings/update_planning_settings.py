"""
Updates the planning settings and audits the change in one unit of work. A
field left out keeps its value. booking_quality_since is not editable: it
marks when the planning features started to judge bookings, and moving it
would hide or bring back what the booking quality view reported.

A change made while the old or the new scheduler mode is experimental
requests a recompute after its commit: a switch of the mode dates with the
other scheduler at once, and the engine reads the other planning settings.
"""

from dataclasses import replace

from src.modules.fulfillment.application.dto.admin_settings_dto.planning import (
    AdminPlanningSettingsResult,
)
from src.modules.fulfillment.application.dto.admin_settings_dto.planning import (
    UpdatePlanningSettingsCommand,
)
from src.modules.fulfillment.application.mappers.admin_settings_mapper.planning import (
    PlanningSettingsMapper,
)
from src.modules.fulfillment.domain.entities.admin_settings.planning import (
    SELECTABLE_SCHEDULER_MODES,
)
from src.modules.fulfillment.domain.errors import SchedulerModeNotOfferedError
from src.modules.fulfillment.domain.value_objects.plan_kind import SchedulerMode
from src.modules.fulfillment.ports.outbound.fulfillment_settings_repository import (
    IFulfillmentSettingsRepository,
)
from src.modules.platform.application.services.schedule_recompute_port import ScheduleRecompute
from src.modules.platform.application.services.schedule_recompute_port import (
    recompute_schedule_after_commit,
)
from src.modules.platform.domain.entities.admin_settings.audit import AdminSettingsAuditEntry
from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.services.settings_rules import SettingsRules
from src.modules.platform.infrastructure.logging.logger import log
from src.modules.platform.ports.outbound.unit_of_work_port import IUnitOfWork


class UpdatePlanningSettings:
    def __init__(
        self,
        repo: IFulfillmentSettingsRepository,
        *,
        uow: IUnitOfWork,
        recompute_schedule: ScheduleRecompute | None = None,
    ) -> None:
        self._repo = repo
        self._uow = uow
        self._recompute = recompute_schedule

    async def execute(
        self, actor: User, cmd: UpdatePlanningSettingsCommand
    ) -> AdminPlanningSettingsResult:
        SettingsRules.assert_can_write(actor)

        if cmd.scheduler_mode is not None and cmd.scheduler_mode not in SELECTABLE_SCHEDULER_MODES:
            raise SchedulerModeNotOfferedError(
                f"The scheduler mode {cmd.scheduler_mode.value} cannot be chosen yet."
            )
        current = await self._repo.get_planning()
        changes = cmd.model_dump(exclude_none=True)
        settings = replace(current, **changes)
        saved = await self._repo.save_planning(settings)
        await self._repo.append_audit(
            AdminSettingsAuditEntry.by_actor(
                actor,
                settings_domain="planning",
                summary=f"Planning settings updated by {actor.username}.",
            )
        )
        await self._uow.commit()
        if SchedulerMode.EXPERIMENTAL in (current.scheduler_mode, saved.scheduler_mode):
            await recompute_schedule_after_commit(
                self._recompute,
                after="changing the planning settings; the change itself is committed.",
            )

        log.info("Updated planning settings.")
        return PlanningSettingsMapper.planning_to_result(saved)
