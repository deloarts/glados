"""
Repository interfaces for crews and shifts.
"""

from dataclasses import dataclass
from typing import Protocol
from typing import runtime_checkable

from src.modules.fulfillment.domain.entities.crew import Crew
from src.modules.fulfillment.domain.entities.shift import Shift
from src.shared_kernel.domain.services.list_order import ListEntry


@dataclass
class CrewFilterDto:
    skip: int | None = None
    limit: int | None = None
    search: str | None = None
    member_id: int | None = None
    include_archived: bool = False


@runtime_checkable
class ICrewRepository(Protocol):
    async def get_by_id(self, id: int) -> Crew | None:
        """Regardless of `archived`, references must resolve."""
        ...

    async def get_multi(self, filters: CrewFilterDto) -> tuple[int, list[Crew]]:
        """A page of crews in their hand-kept order."""
        ...

    async def get_all(self) -> list[Crew]:
        """Every crew that is not archived, unpaginated, for the crew load."""
        ...

    async def get_list_order(self) -> list[ListEntry]: ...
    async def next_sort_order(self) -> int: ...
    async def set_sort_orders(self, sort_orders: dict[int, int]) -> None: ...
    async def save(self, item: Crew) -> Crew: ...


@dataclass
class ShiftFilterDto:
    skip: int | None = None
    limit: int | None = None
    search: str | None = None
    include_archived: bool = False


@runtime_checkable
class IShiftRepository(Protocol):
    async def get_by_id(self, id: int) -> Shift | None:
        """Regardless of `archived`, a person's default shift must resolve."""
        ...

    async def get_by_ids(self, ids: list[int]) -> list[Shift]: ...
    async def get_multi(self, filters: ShiftFilterDto) -> tuple[int, list[Shift]]: ...
    async def get_list_order(self) -> list[ListEntry]: ...
    async def next_sort_order(self) -> int: ...
    async def set_sort_orders(self, sort_orders: dict[int, int]) -> None: ...
    async def save(self, item: Shift) -> Shift: ...
