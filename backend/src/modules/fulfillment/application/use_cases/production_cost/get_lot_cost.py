"""
Reads what one lot cost so far, and what its open orders are expected to
cost. Needs read:costs.
"""

from src.modules.fulfillment.application.dto.production_cost_dto import LotCostResult
from src.modules.fulfillment.application.dto.production_cost_dto import LotCostWithOpenOrdersResult
from src.modules.fulfillment.application.dto.production_cost_dto import OpenOrdersCostResult
from src.modules.fulfillment.application.services.lot_costs import LotCosts
from src.modules.fulfillment.application.services.planned_order_costs import PlannedOrderCost
from src.modules.fulfillment.application.services.planned_order_costs import PlannedOrderCosts
from src.modules.fulfillment.domain.entities.production_lot import ProductionLot
from src.modules.fulfillment.domain.errors import LotNotFoundError
from src.modules.fulfillment.domain.value_objects.production_status import (
    TERMINAL_PRODUCTION_ORDER_STATUSES,
)
from src.modules.fulfillment.ports.outbound.repositories.production_lot_repository import (
    IProductionLotRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_order_repository import (
    IProductionOrderRepository,
)
from src.modules.platform.application.services.lookup import found_or_raise
from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.services.cost_permission_rules import assert_can_read_costs


class GetLotCost:
    def __init__(
        self,
        lots: IProductionLotRepository,
        orders: IProductionOrderRepository,
        costs: LotCosts,
        planned: PlannedOrderCosts,
    ) -> None:
        self._lots = lots
        self._orders = orders
        self._costs = costs
        self._planned = planned

    async def execute(self, actor: User, lot_id: int) -> LotCostWithOpenOrdersResult:
        assert_can_read_costs(actor)
        lot = found_or_raise(
            await self._lots.get_by_id(lot_id),
            LotNotFoundError,
            f"Production lot #{lot_id} not found.",
        )
        [cost] = await self._costs.read([lot])
        return LotCostWithOpenOrdersResult(
            **LotCostResult.model_validate(cost, from_attributes=True).model_dump(),
            open=await self._open_orders(lot),
        )

    async def _open_orders(self, lot: ProductionLot) -> OpenOrdersCostResult:
        orders = await self._orders.get_by_lot_position_ids(
            sorted(p.id for p in lot.positions), facts_only=True
        )
        planned = await self._planned.read(
            [o for o in orders if o.status not in TERMINAL_PRODUCTION_ORDER_STATUSES]
        )
        known = [p.parts for p in planned.values() if isinstance(p, PlannedOrderCost)]
        machine = sum(p.machine for p in known)
        labour = sum(p.labour for p in known)
        return OpenOrdersCostResult(
            orders=len(planned),
            machine=machine,
            labour=labour,
            total=machine + labour,
            unknown_orders=len(planned) - len(known),
        )
