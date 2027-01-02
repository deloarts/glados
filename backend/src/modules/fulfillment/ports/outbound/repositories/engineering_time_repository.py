"""
Repository interface for the engineering time entries.
"""

from typing import Protocol
from typing import runtime_checkable

from src.modules.fulfillment.domain.entities.engineering_time import EngineeringTime


@runtime_checkable
class IEngineeringTimeRepository(Protocol):
    async def get_by_id(self, id: int) -> EngineeringTime | None: ...

    async def get_by_made_item_id(self, made_item_id: int) -> list[EngineeringTime]:
        """Every entry of one made item revision, newest day first."""
        ...

    async def get_uncosted(self) -> list[EngineeringTime]:
        """Every entry without a cost, by day."""
        ...

    async def save(self, item: EngineeringTime) -> EngineeringTime: ...
    async def delete(self, item: EngineeringTime) -> None: ...
