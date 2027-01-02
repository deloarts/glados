"""
Repository interface for the frozen costs of completed production orders, and
the reads the cost pass needs to find the orders still without one.
"""

from dataclasses import dataclass
from datetime import date
from datetime import datetime
from datetime import tzinfo
from typing import Protocol
from typing import runtime_checkable

from src.modules.fulfillment.domain.entities.production_order_cost import ProductionOrderCost


@dataclass(frozen=True)
class UncostedOrder:
    order_id: int
    machine_id: int | None
    completed_at: datetime


@dataclass(frozen=True, kw_only=True)
class CostScope:
    """Which completed orders a report covers. The days are inclusive."""

    date_from: date
    date_to: date
    machine_id: int | None = None
    machine_pool_id: int | None = None
    project_id: int | None = None
    customer_id: int | None = None


@dataclass(frozen=True)
class CompletedOrderCost:
    machine_id: int | None
    completed_at: datetime
    machine: int
    labour: int


@dataclass(frozen=True)
class ProjectCostSums:
    machine: int
    labour: int
    completed_orders: int
    uncosted_orders: int


@runtime_checkable
class IProductionOrderCostRepository(Protocol):
    async def add(self, cost: ProductionOrderCost) -> ProductionOrderCost: ...

    async def mark_outdated_superseded(self, at: datetime) -> int:
        """Marks every active cost whose learning sample was superseded, and
        returns how many there were."""
        ...

    async def get_uncosted(self) -> list[UncostedOrder]:
        """Orders with an active learning sample and no active cost, oldest
        completion first. An order without any booked time is left out,
        since its time is unknown rather than zero."""
        ...

    async def get_active_by_order_ids(self, order_ids: list[int]) -> list[ProductionOrderCost]: ...

    async def get_project_sums(self, project_id: int) -> ProjectCostSums:
        """The active costs of one project, and how many of its completed
        orders have none."""
        ...

    async def get_completed_between(
        self, scope: CostScope, zone: tzinfo
    ) -> list[CompletedOrderCost]:
        """The active costs of the orders completed in the scope, whose days
        are read in `zone`."""
        ...

    async def count_uncosted_between(self, scope: CostScope, zone: tzinfo) -> int:
        """How many orders completed in the scope have no cost, those
        without any booked time included."""
        ...

    async def get_awaiting_replacement(self) -> dict[int, ProductionOrderCost]:
        """The most recent superseded cost of each order that has no active
        one, by order id."""
        ...
