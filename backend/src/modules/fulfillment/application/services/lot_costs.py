"""
Gathers what lots cost from their material demands, their order lines and
the frozen costs of their production orders (domain/services/lot_cost_rules.py).
It checks no permission, so a use case that returns its result does.
"""

from collections import defaultdict
from collections.abc import Iterable
from collections.abc import Sequence
from datetime import datetime

from src.modules.fulfillment.domain.entities.order_item import OrderItem
from src.modules.fulfillment.domain.entities.production_lot import ProductionLot
from src.modules.fulfillment.domain.entities.source_item_allocation import (
    SourceItemDemandAllocation,
)
from src.modules.fulfillment.domain.entities.source_item_demand_item import SourceItemDemandItem
from src.modules.fulfillment.domain.services.lot_cost_rules import PLACED_LINE_STATUSES
from src.modules.fulfillment.domain.services.lot_cost_rules import LotCost
from src.modules.fulfillment.domain.services.lot_cost_rules import LotPurchase
from src.modules.fulfillment.domain.services.lot_cost_rules import extra_cost_shares
from src.modules.fulfillment.domain.services.lot_cost_rules import line_purchase
from src.modules.fulfillment.domain.services.lot_cost_rules import stock_purchase
from src.modules.fulfillment.domain.services.lot_cost_rules import sum_lot_cost
from src.modules.fulfillment.domain.value_objects.lot_cost import LotPurchaseBasis
from src.modules.fulfillment.domain.value_objects.lot_cost import LotPurchaseKind
from src.modules.fulfillment.domain.value_objects.lot_status import LotStatus
from src.modules.fulfillment.domain.value_objects.production_status import ProductionOrderStatus
from src.modules.fulfillment.domain.value_objects.source_item_demand_status import (
    SourceItemAllocationSource,
)
from src.modules.fulfillment.domain.value_objects.source_item_demand_status import (
    SourceItemDemandStatus,
)
from src.modules.fulfillment.ports.outbound.repositories.order_repository import (
    IOrderItemRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.order_repository import IOrderRepository
from src.modules.fulfillment.ports.outbound.repositories.production_order_cost_repository import (
    IProductionOrderCostRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_order_repository import (
    IProductionOrderRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.source_item_demand_repository import (
    ISourceItemAllocationRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.source_item_demand_repository import (
    ISourceItemDemandRepository,
)
from src.modules.platform.domain.services.quantities import quantity_gt


class LotCosts:
    def __init__(
        self,
        demands: ISourceItemDemandRepository,
        allocations: ISourceItemAllocationRepository,
        orders: IOrderRepository,
        order_items: IOrderItemRepository,
        production_orders: IProductionOrderRepository,
        costs: IProductionOrderCostRepository,
    ) -> None:
        self._demands = demands
        self._allocations = allocations
        self._orders = orders
        self._order_items = order_items
        self._production_orders = production_orders
        self._costs = costs

    async def read(self, lots: Sequence[ProductionLot]) -> list[LotCost]:
        """What each lot cost so far, in the order given. The lots come with
        their positions."""
        if not lots:
            return []
        lot_of_position = {p.id: lot.id for lot in lots for p in lot.positions}
        purchases = await self._purchases(lots, lot_of_position)
        finished = [
            o
            for o in await self._production_orders.get_by_lot_position_ids(
                sorted(lot_of_position), facts_only=True
            )
            if o.status == ProductionOrderStatus.COMPLETED
        ]
        costs = {
            c.production_order_id: c
            for c in await self._costs.get_active_by_order_ids([o.id for o in finished])
        }
        result: list[LotCost] = []
        for lot in lots:
            own = [o.id for o in finished if lot_of_position[o.lot_position_id] == lot.id]
            result.append(
                sum_lot_cost(
                    lot.id,
                    lot.lot_number,
                    purchases[lot.id],
                    [costs[i] for i in own if i in costs],
                    sum(1 for i in own if i not in costs),
                    lot.quantity_completed if lot.status == LotStatus.COMPLETED else 0.0,
                )
            )
        return result

    async def _purchases(
        self, lots: Sequence[ProductionLot], lot_of_position: dict[int, int]
    ) -> dict[int, list[LotPurchase]]:
        found: dict[int, list[LotPurchase]] = defaultdict(list)
        demands = [
            d
            for d in await self._demands.get_by_lot_ids([lot.id for lot in lots])
            if d.status != SourceItemDemandStatus.CANCELED
        ]
        allocations = await self._allocations.get_by_demand_item_ids([d.id for d in demands])
        material_lines = await self._order_items.get_by_ids(
            sorted({a.order_item_id for a in allocations if a.order_item_id is not None})
        )
        external_lines = await self._order_items.get_by_lot_position_ids(sorted(lot_of_position))
        extras = await self._extra_costs([*material_lines, *external_lines])
        lines = {line.id: line for line in material_lines}
        by_id = {lot.id: lot for lot in lots}

        for lot in lots:
            if lot.source_made_item_id is not None:
                found[lot.id].append(_rework_input(lot))
        for demand in demands:
            own = [a for a in allocations if a.demand_item_id == demand.id]
            lot = by_id[demand.lot_id]
            for allocation in own:
                line = lines.get(allocation.order_item_id or 0)
                if line is not None and line.status in PLACED_LINE_STATUSES:
                    found[lot.id].append(
                        line_purchase(
                            LotPurchaseKind.MATERIAL,
                            line,
                            allocation.quantity,
                            extras.get(line.id, 0.0),
                        )
                    )
            found[lot.id].extend(await self._from_stock(lot, demand, own))
        for line in sorted(external_lines, key=lambda item: item.id):
            if line.status in PLACED_LINE_STATUSES and line.lot_position_id is not None:
                found[lot_of_position[line.lot_position_id]].append(
                    line_purchase(
                        LotPurchaseKind.EXTERNAL_WORK,
                        line,
                        line.quantity,
                        extras.get(line.id, 0.0),
                    )
                )
        return found

    async def _extra_costs(self, lines: Iterable[OrderItem]) -> dict[int, float]:
        """Each line's extra costs, which takes every line of its order."""
        order_ids = sorted({line.order_id for line in lines})
        if not order_ids:
            return {}
        siblings: dict[int, list[OrderItem]] = defaultdict(list)
        for line in await self._order_items.get_by_order_ids(order_ids):
            siblings[line.order_id].append(line)
        shares: dict[int, float] = {}
        for order in await self._orders.get_by_ids(order_ids):
            shares |= extra_cost_shares(siblings[order.id], order.extra_costs)
        return shares

    async def _from_stock(
        self,
        lot: ProductionLot,
        demand: SourceItemDemandItem,
        allocations: Sequence[SourceItemDemandAllocation],
    ) -> list[LotPurchase]:
        """What the demand took from stock. A demand a user marked fulfilled
        by hand covers the rest the same way, unless the lot ended early and
        never needed it."""
        taken: list[tuple[float, datetime]] = [
            (a.quantity, a.created_at or demand.created)
            for a in allocations
            if a.source == SourceItemAllocationSource.STOCK
        ]
        rest = demand.quantity - sum(a.quantity for a in allocations)
        ended_early = lot.canceled_at or lot.force_completed_at or lot.status == LotStatus.SCRAPPED
        if (
            demand.fulfilled_manually_at is not None
            and demand.id == lot.input_demand_id
            and not ended_early
            and quantity_gt(rest, 0.0)
        ):
            taken.append((rest, demand.fulfilled_manually_at))
        return [
            stock_purchase(
                lot.source_label,
                quantity,
                demand.unit,
                demand.items_per_unit,
                await self._order_items.get_last_priced_line(
                    source_item_id=demand.source_item_id,
                    bought_item_id=demand.bought_item_id,
                    by=at,
                ),
            )
            for quantity, at in taken
            if quantity_gt(quantity, 0.0)
        ]


def _rework_input(lot: ProductionLot) -> LotPurchase:
    return LotPurchase(
        kind=LotPurchaseKind.MATERIAL,
        basis=LotPurchaseBasis.MADE_ITEM,
        name=lot.source_label,
        quantity=lot.quantity,
        unit="pcs",
        amount=None,
    )
