"""
Uncommits one order: it becomes provisional, so the next Auto-Plan run may
move it again, and it draws people's minutes after the committed orders.
Its committing plan keeps the record. Requests a recompute after the commit.
"""

from src.modules.fulfillment.application.dto.production_order_dto import ProductionOrderResult
from src.modules.fulfillment.application.mappers.production_order_mapper import (
    ProductionOrderMapper,
)
from src.modules.fulfillment.application.services.commitments import Commitments
from src.modules.fulfillment.application.use_cases.production_schedule.recompute_machine_schedule import (
    RecomputeMachineSchedule,
)
from src.modules.fulfillment.domain.errors import ProductionOrderNotFoundError
from src.modules.fulfillment.domain.services.production_order_rules import ProductionOrderRules
from src.modules.fulfillment.ports.outbound.repositories.production_order_repository import (
    IProductionOrderRepository,
)
from src.modules.platform.application.services.lookup import found_or_raise
from src.modules.platform.application.services.schedule_recompute_port import (
    recompute_schedule_after_commit,
)
from src.modules.platform.domain.entities.user import User
from src.modules.platform.infrastructure.logging.logger import log
from src.modules.platform.ports.outbound.unit_of_work_port import IUnitOfWork


class UncommitProductionOrder:
    def __init__(
        self,
        order_repo: IProductionOrderRepository,
        commitments: Commitments,
        recompute_schedule: RecomputeMachineSchedule | None = None,
        *,
        uow: IUnitOfWork,
    ) -> None:
        self._orders = order_repo
        self._commitments = commitments
        self._recompute = recompute_schedule
        self._uow = uow

    async def execute(self, actor: User, production_order_id: int) -> ProductionOrderResult:
        ProductionOrderRules.assert_can_commit(actor)
        order = found_or_raise(
            await self._orders.get_by_id(production_order_id),
            ProductionOrderNotFoundError,
            f"Production order #{production_order_id} not found.",
        )
        if order.committed_plan_id is None:
            return ProductionOrderMapper.to_result(order)
        await self._commitments.uncommit([order])
        await self._uow.commit()
        log.info(f"Uncommitted production order #{order.id} by {actor.username}.")
        await recompute_schedule_after_commit(
            self._recompute,
            after=f"uncommitting production order #{order.id}; the change itself is committed.",
        )
        return ProductionOrderMapper.to_result(order)
