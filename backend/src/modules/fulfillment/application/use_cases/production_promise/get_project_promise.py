"""
The "all made parts ready" promise of one project, for the project view.
It lives in Planning & fulfillment, which computes it, and the project page
reads it from here, so the project response Workspace shares with the
`pat` API stays as it is.
"""

from src.modules.fulfillment.application.dto.promise_dto import ProjectPromiseResult
from src.modules.fulfillment.ports.outbound.repositories.production_lot_repository import (
    IProductionLotRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.promise_status_repository import (
    IPromiseStatusRepository,
)


class GetProjectPromise:
    def __init__(self, promises: IPromiseStatusRepository, lots: IProductionLotRepository) -> None:
        self._promises = promises
        self._lots = lots

    async def execute(self, project_id: int) -> ProjectPromiseResult | None:
        """The project's promise, or None before a walk computed one."""
        rows = await self._promises.get_project_statuses_by_project_ids([project_id])
        if not rows:
            return None
        row = rows[0]
        lot = await self._lots.get_by_id(row.deciding_lot_id) if row.deciding_lot_id else None
        return ProjectPromiseResult.of(row, lot.lot_number if lot is not None else None)
