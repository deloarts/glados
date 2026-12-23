"""
Enters the setup a planner or the floor expects for a queued order's run
(expected_setup.py), with the order that stands before it on its machine
now, so the order is flagged once another one takes that place. Clearing it
lets the estimated setup of the steps count again. Entering it needs the
right to update production orders, and on a pinned order the right to
manage them, which the floor holds, so a hand-planned order can still get
its setup.
"""

from src.modules.fulfillment.application.dto.production_order_dto import ProductionOrderResult
from src.modules.fulfillment.application.dto.production_order_dto import SetExpectedSetupCommand
from src.modules.fulfillment.application.mappers.production_order_mapper import (
    ProductionOrderMapper,
)
from src.modules.fulfillment.domain.errors import ProductionOrderInvalidStatusTransitionError
from src.modules.fulfillment.domain.errors import ProductionOrderNotFoundError
from src.modules.fulfillment.domain.services.expected_setup import previous_order_ids
from src.modules.fulfillment.domain.services.production_order_rules import ProductionOrderRules
from src.modules.fulfillment.domain.value_objects.production_status import ProductionOrderStatus
from src.modules.fulfillment.ports.outbound.repositories.production_order_repository import (
    IProductionOrderRepository,
)
from src.modules.platform.application.services.lookup import found_or_raise
from src.modules.platform.application.services.schedule_recompute_port import ScheduleRecompute
from src.modules.platform.application.services.schedule_recompute_port import (
    recompute_schedule_after_commit,
)
from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.services.edit_version import assert_edit_version
from src.modules.platform.domain.services.edit_version import bump_edit_version
from src.modules.platform.infrastructure.logging.logger import log
from src.modules.platform.ports.outbound.unit_of_work_port import IUnitOfWork
from src.shared_kernel.domain.services.changelog_service import append_changelog
from src.shared_kernel.domain.services.clock import now_utc


class SetExpectedSetup:
    def __init__(
        self,
        order_repo: IProductionOrderRepository,
        recompute_schedule: ScheduleRecompute | None = None,
        *,
        uow: IUnitOfWork,
    ) -> None:
        self._orders = order_repo
        self._recompute = recompute_schedule
        self._uow = uow

    async def execute(
        self, actor: User, production_order_id: int, cmd: SetExpectedSetupCommand
    ) -> ProductionOrderResult:
        ProductionOrderRules.assert_can_write(actor)
        order = found_or_raise(
            await self._orders.get_by_id(production_order_id),
            ProductionOrderNotFoundError,
            f"Production order #{production_order_id} not found.",
        )
        ProductionOrderRules.assert_can_update(actor, order)
        if order.status != ProductionOrderStatus.QUEUED:
            raise ProductionOrderInvalidStatusTransitionError(
                f"Production order #{order.id} is {order.status.value}; only a queued order "
                "takes an expected setup."
            )
        assert_edit_version(order, cmd.expected_edit_version, what=f"Production order #{order.id}")

        minutes = cmd.expected_setup_minutes
        predecessor: int | None = None
        if minutes is not None and order.machine_id is not None:
            queue = await self._orders.get_live_by_machine_ids([order.machine_id])
            predecessor = previous_order_ids(queue).get(order.id)
        order.expected_setup_minutes = minutes
        order.expected_setup_predecessor_order_id = predecessor
        note = (
            f"Expected setup set to {minutes} min."
            if minutes is not None
            else "Expected setup cleared."
        )
        bump_edit_version(order)
        order.changed = now_utc()
        order.changes = append_changelog(order.changes, actor.full_name, note)
        saved = await self._orders.save(order)
        await self._uow.commit()
        log.info(f"Production order #{order.id} - {note}")
        await recompute_schedule_after_commit(
            self._recompute,
            after=f"setting the expected setup of production order #{order.id}; it is committed.",
        )
        return ProductionOrderMapper.to_result(saved)
