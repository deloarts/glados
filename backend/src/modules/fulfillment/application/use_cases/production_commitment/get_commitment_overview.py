"""
Where the floor's commitment stands per resource, for the "extend
commitment" dialog: how far each machine, pool and the manual work is
committed, when it was last committed, whether that is stale, how many
orders an extension would commit, and which committed orders' forecast left
their committed day. Read from the dates the last recompute stored.
"""

from src.modules.fulfillment.application.dto.production_commitment_dto import (
    CommitmentOverviewResult,
)
from src.modules.fulfillment.application.dto.production_commitment_dto import CommitmentShiftResult
from src.modules.fulfillment.application.dto.production_commitment_dto import (
    ResourceCommitmentResult,
)
from src.modules.fulfillment.application.services.commitments import commit_horizon
from src.modules.fulfillment.domain.services.commitment_rules import redated_days
from src.modules.fulfillment.domain.services.commitment_rules import resource_commitments
from src.modules.fulfillment.ports.outbound.fulfillment_settings_repository import (
    IFulfillmentSettingsRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.machine_calendar_repository import (
    IMachineCalendarRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.machine_pool_repository import (
    IMachinePoolRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_machine_repository import (
    IProductionMachineRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_order_repository import (
    IProductionOrderRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_plan_repository import (
    IProductionPlanRepository,
)
from src.shared_kernel.domain.services.clock import now_utc


class GetCommitmentOverview:
    def __init__(
        self,
        order_repo: IProductionOrderRepository,
        plan_repo: IProductionPlanRepository,
        machine_repo: IProductionMachineRepository,
        pool_repo: IMachinePoolRepository,
        settings_repo: IFulfillmentSettingsRepository,
        calendar_repo: IMachineCalendarRepository,
    ) -> None:
        self._orders = order_repo
        self._plans = plan_repo
        self._machines = machine_repo
        self._pools = pool_repo
        self._settings = settings_repo
        self._calendars = calendar_repo

    async def execute(self) -> CommitmentOverviewResult:
        horizon = await commit_horizon(self._settings, self._calendars, now_utc())
        orders = await self._orders.get_all_non_terminal()
        entries = resource_commitments(
            orders,
            await self._plans.last_commits(),
            horizon.end,
            horizon.today,
            horizon.planning.commit_stale_working_days,
            horizon.calendar,
            horizon.zone,
        )
        machine_names = {m.id: m.internal_name for m in await self._machines.get_all()}
        pool_names = {p.id: p.name for p in await self._pools.get_all()}
        shifted = redated_days(orders, horizon.zone)
        by_id = {o.id: o for o in orders}
        return CommitmentOverviewResult(
            horizon_working_days=horizon.planning.commit_horizon_working_days,
            committed_through=horizon.last_day,
            dispatch_tolerance=horizon.planning.dispatch_tolerance,
            stale_after_working_days=horizon.planning.commit_stale_working_days,
            resources=[
                ResourceCommitmentResult(
                    machine_id=entry.resource[0],
                    machine_pool_id=entry.resource[1],
                    name=(
                        machine_names.get(entry.resource[0], "")
                        if entry.resource[0] is not None
                        else pool_names.get(entry.resource[1], "")
                        if entry.resource[1] is not None
                        else ""
                    ),
                    committed_through=entry.committed_through,
                    last_commit=entry.last_commit,
                    stale=entry.stale,
                    new_orders=entry.new_orders,
                )
                for entry in entries
            ],
            shifted=[
                CommitmentShiftResult(
                    order_id=order_id,
                    production_order_number=by_id[order_id].production_order_number,
                    lot_number=by_id[order_id].lot_number,
                    committed_day=committed_day,
                    forecast_day=day,
                )
                for order_id, day in sorted(shifted.items())
                if (committed_day := by_id[order_id].committed_day) is not None
            ],
        )
