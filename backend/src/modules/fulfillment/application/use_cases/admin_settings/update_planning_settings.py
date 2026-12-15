"""
Updates the planning settings and audits the change in one unit of work. A
field left out keeps its value. booking_quality_since is not editable: it
marks when the planning features started to judge bookings, and moving it
would hide or bring back what the booking quality view reported.

Every change requests a recompute after its commit, since the engine reads
the planning settings.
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
        # The engine reads the planning settings, so their change can move a date.
        await recompute_schedule_after_commit(
            self._recompute,
            after="changing the planning settings; the change itself is committed.",
        )

        log.info("Updated planning settings.")
        return PlanningSettingsMapper.planning_to_result(saved)
