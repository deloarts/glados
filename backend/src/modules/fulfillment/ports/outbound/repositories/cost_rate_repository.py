"""
Repository interface for the hourly cost rates.
"""

from datetime import date
from typing import Protocol
from typing import runtime_checkable

from src.modules.fulfillment.domain.entities.cost_rate import CostRate
from src.modules.fulfillment.domain.value_objects.cost_rate_kind import CostRateKind


@runtime_checkable
class ICostRateRepository(Protocol):
    async def get_by_id(self, id: int) -> CostRate | None: ...

    async def get_history(self, kind: CostRateKind, machine_id: int | None) -> list[CostRate]:
        """Every rate of one machine or kind of labour, newest start first."""
        ...

    async def get_started_by(self, day: date) -> list[CostRate]:
        """Every rate of every machine and kind that starts by `day`."""
        ...

    async def get_used_ids(self, rate_ids: list[int]) -> set[int]:
        """Those of the rates that the cost of a production order, superseded
        ones included, or of engineering time was computed with."""
        ...

    async def save(self, item: CostRate) -> CostRate: ...
    async def delete(self, item: CostRate) -> None: ...
