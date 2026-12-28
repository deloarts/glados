"""
Repository interface for the stored lot and project promises. The promise
service reads every row, works out the new state and writes back the rows
that changed; the read paths load rows by lot or project.
"""

from typing import Protocol
from typing import runtime_checkable

from src.modules.fulfillment.domain.entities.promise_status import LotPromiseStatus
from src.modules.fulfillment.domain.entities.promise_status import ProjectPromiseStatus
from src.modules.fulfillment.domain.value_objects.promise_status import PromiseStatus


@runtime_checkable
class IPromiseStatusRepository(Protocol):
    async def get_open_lot_ids(self) -> list[int]:
        """The ids of every lot that is neither a draft nor terminal, the
        lots that carry a promise."""
        ...

    async def get_completed_lot_ids(self) -> set[int]:
        """The ids of the completed lots that still have a promise row."""
        ...

    async def get_all_lot_statuses(self) -> list[LotPromiseStatus]: ...

    async def get_lot_statuses_by_lot_ids(self, lot_ids: list[int]) -> list[LotPromiseStatus]: ...

    async def get_lot_ids_with_status(self, status: PromiseStatus) -> list[int]:
        """The lots whose held, unfrozen status is `status`."""
        ...

    async def get_all_project_statuses(self) -> list[ProjectPromiseStatus]: ...

    async def get_project_statuses_by_project_ids(
        self, project_ids: list[int]
    ) -> list[ProjectPromiseStatus]: ...

    async def save_lot_statuses(self, statuses: list[LotPromiseStatus]) -> None:
        """Inserts or updates each row by its lot, without commit."""
        ...

    async def mark_lot_promises_committed(
        self, plan_id: int, lot_ids: list[int] | None, *, overwrite: bool
    ) -> int:
        """Commits the current forecast finish of the open lots' rows, every
        open row for `lot_ids` None, under `plan_id`, and returns how many it
        committed. Without `overwrite` a row with a committed promise keeps it;
        the first committed promise is never overwritten. Without commit."""
        ...

    async def save_project_statuses(self, statuses: list[ProjectPromiseStatus]) -> None:
        """Inserts or updates each row by its project, without commit."""
        ...

    async def delete_lot_statuses(self, lot_ids: list[int]) -> None: ...

    async def delete_project_statuses(self, project_ids: list[int]) -> None: ...
