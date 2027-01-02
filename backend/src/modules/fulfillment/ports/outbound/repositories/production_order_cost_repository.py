"""
Repository interface for the frozen costs of completed production orders, and
the reads the cost pass needs to find the orders still without one.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from typing import runtime_checkable

from src.modules.fulfillment.domain.entities.production_order_cost import ProductionOrderCost


@dataclass(frozen=True)
class UncostedOrder:
    order_id: int
    machine_id: int | None
    completed_at: datetime


@runtime_checkable
class IProductionOrderCostRepository(Protocol):
    async def add(self, cost: ProductionOrderCost) -> ProductionOrderCost: ...

    async def supersede_outdated(self, at: datetime) -> int:
        """Marks every active cost whose learning sample was superseded, and
        returns how many there were."""
        ...

    async def get_uncosted(self) -> list[UncostedOrder]:
        """Orders with an active learning sample and no active cost, oldest
        completion first. An order without any booked time is left out,
        since its time is unknown rather than zero."""
        ...

    async def get_active_by_order_ids(self, order_ids: list[int]) -> list[ProductionOrderCost]: ...

    async def get_awaiting_replacement(self) -> dict[int, ProductionOrderCost]:
        """The most recent superseded cost of each order that has no active
        one, by order id."""
        ...

    async def get_used_rate_ids(self, rate_ids: list[int]) -> set[int]:
        """Those of the rates that a cost was computed with, a superseded
        cost included."""
        ...
