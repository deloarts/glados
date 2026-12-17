"""
Extends the floor's commitment up to today plus the committed horizon: every
open order that starts before the horizon ends is committed for its forecast
day, and every committed order is recorded again, so the new plan holds the
whole committed week and marks each resource as freshly committed. With
"re-date, keep the sequence" every committed order also takes its forecast
day as its committed day; nothing moves either way. Every open lot without a
committed promise gets its forecast finish committed. It reads the dates the
last recompute stored and requests a recompute after its commit, since a
committed order draws people's minutes before a provisional one.
"""

from src.modules.fulfillment.application.dto.production_commitment_dto import (
    ExtendCommitmentCommand,
)
from src.modules.fulfillment.application.dto.production_commitment_dto import ExtendCommitmentResult
from src.modules.fulfillment.application.services.commitments import Commitments
from src.modules.fulfillment.application.services.commitments import commit_horizon
from src.modules.fulfillment.application.use_cases.production_schedule.recompute_machine_schedule import (
    RecomputeMachineSchedule,
)
from src.modules.fulfillment.domain.services.commitment_rules import day_of
from src.modules.fulfillment.domain.services.commitment_rules import is_open
from src.modules.fulfillment.domain.services.commitment_rules import redated_days
from src.modules.fulfillment.domain.services.commitment_rules import to_commit
from src.modules.fulfillment.domain.services.production_order_rules import ProductionOrderRules
from src.modules.fulfillment.domain.value_objects.plan_kind import PlanKind
from src.modules.fulfillment.ports.outbound.fulfillment_settings_repository import (
    IFulfillmentSettingsRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.machine_calendar_repository import (
    IMachineCalendarRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_order_repository import (
    IProductionOrderRepository,
)
from src.modules.platform.application.services.schedule_recompute_port import (
    recompute_schedule_after_commit,
)
from src.modules.platform.domain.entities.user import User
from src.modules.platform.infrastructure.logging.logger import log
from src.modules.platform.ports.outbound.unit_of_work_port import IUnitOfWork
from src.shared_kernel.domain.services.clock import now_utc


class ExtendCommitment:
    def __init__(
        self,
        order_repo: IProductionOrderRepository,
        settings_repo: IFulfillmentSettingsRepository,
        calendar_repo: IMachineCalendarRepository,
        commitments: Commitments,
        recompute_schedule: RecomputeMachineSchedule | None = None,
        *,
        uow: IUnitOfWork,
    ) -> None:
        self._orders = order_repo
        self._settings = settings_repo
        self._calendars = calendar_repo
        self._commitments = commitments
        self._recompute = recompute_schedule
        self._uow = uow

    async def execute(self, actor: User, cmd: ExtendCommitmentCommand) -> ExtendCommitmentResult:
        ProductionOrderRules.assert_can_commit(actor)
        horizon = await commit_horizon(self._settings, self._calendars, now_utc())
        orders = await self._orders.get_all_non_terminal()
        new = to_commit(orders, horizon.end)
        days = {o.id: day_of(o.planned_start, horizon.zone) for o in new if o.planned_start}
        redated = redated_days(orders, horizon.zone) if cmd.redate else {}
        days.update(redated)
        committed = [o for o in orders if is_open(o) and o.committed_plan_id is not None]
        plan_id = await self._commitments.record(
            PlanKind.COMMITTED, [*new, *committed], days, horizon.now
        )
        promises = (
            await self._commitments.commit_promises(plan_id, None, overwrite=False)
            if plan_id is not None
            else 0
        )
        await self._uow.commit()
        log.info(
            f"Extended the commitment by {actor.username}: {len(new)} order(s) committed, "
            f"{len(redated)} re-dated, {promises} promise(s)."
        )
        await recompute_schedule_after_commit(
            self._recompute, after="extending the commitment; the commitment itself is committed."
        )
        return ExtendCommitmentResult(
            committed=len(new),
            redated=len(redated),
            promises=promises,
            committed_through=horizon.last_day,
        )
