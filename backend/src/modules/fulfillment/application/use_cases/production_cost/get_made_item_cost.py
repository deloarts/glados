"""Reads what one made item revision cost over its lots. Needs read:costs."""

from src.modules.catalogue.domain.errors import MadeItemNotFoundError
from src.modules.catalogue.ports.outbound.catalogue_queries import IMadeItemQueries
from src.modules.fulfillment.application.dto.production_cost_dto import EngineeringCostResult
from src.modules.fulfillment.application.dto.production_cost_dto import FinishedLotsCostResult
from src.modules.fulfillment.application.dto.production_cost_dto import LotCostResult
from src.modules.fulfillment.application.dto.production_cost_dto import MadeItemCostResult
from src.modules.fulfillment.application.dto.production_cost_dto import MadeItemLotCostResult
from src.modules.fulfillment.application.services.lot_costs import LotCosts
from src.modules.fulfillment.domain.entities.production_lot import ProductionLot
from src.modules.fulfillment.domain.services.lot_cost_rules import LotCost
from src.modules.fulfillment.domain.services.made_item_cost_rules import sum_engineering
from src.modules.fulfillment.domain.services.made_item_cost_rules import sum_finished_lots
from src.modules.fulfillment.domain.value_objects.lot_status import LotStatus
from src.modules.fulfillment.ports.outbound.repositories.engineering_time_repository import (
    IEngineeringTimeRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_lot_repository import (
    IProductionLotRepository,
)
from src.modules.platform.application.services.lookup import found_or_raise
from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.services.cost_permission_rules import assert_can_read_costs

_FINISHED = frozenset({LotStatus.COMPLETED, LotStatus.SCRAPPED})


class GetMadeItemCost:
    def __init__(
        self,
        made_items: IMadeItemQueries,
        lots: IProductionLotRepository,
        engineering: IEngineeringTimeRepository,
        costs: LotCosts,
    ) -> None:
        self._made_items = made_items
        self._lots = lots
        self._engineering = engineering
        self._costs = costs

    async def execute(self, actor: User, made_item_id: int) -> MadeItemCostResult:
        assert_can_read_costs(actor)
        found_or_raise(
            await self._made_items.get_by_id(made_item_id),
            MadeItemNotFoundError,
            f"Made item #{made_item_id} not found.",
        )
        lots = await self._lots.get_by_made_item_id(made_item_id)
        costed = list(zip(lots, await self._costs.read(lots), strict=True))
        finished = sum_finished_lots([cost for lot, cost in costed if lot.status in _FINISHED])
        engineering = sum_engineering(
            await self._engineering.get_by_made_item_id(made_item_id), finished.good_pieces
        )
        return MadeItemCostResult(
            made_item_id=made_item_id,
            finished=FinishedLotsCostResult.model_validate(finished, from_attributes=True),
            engineering=EngineeringCostResult.model_validate(engineering, from_attributes=True),
            lots=[_lot_result(lot, cost) for lot, cost in reversed(costed) if _listed(lot, cost)],
        )


def _listed(lot: ProductionLot, cost: LotCost) -> bool:
    return lot.status != LotStatus.CANCELED or bool(
        cost.total or cost.missing or cost.uncosted_orders
    )


def _lot_result(lot: ProductionLot, cost: LotCost) -> MadeItemLotCostResult:
    return MadeItemLotCostResult(
        **LotCostResult.model_validate(cost, from_attributes=True).model_dump(),
        status=lot.status,
        project_id=lot.project_id,
        project_number=lot.project_number,
        quantity=lot.quantity,
        completed_at=lot.completed_at,
    )
