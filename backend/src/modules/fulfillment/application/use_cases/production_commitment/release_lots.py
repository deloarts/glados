"""
Releases lots to the floor for a planner (lot_release.py), from the release
dialog or a lot's page. The recompute after the commit plans the released
lots' orders in their place, and the next extension of the commitment
commits those inside the horizon. Release needs the planning permission, as
every commitment does, and is one way. A lot that is not ready for release
is released all the same, since the dialog only warns, and a lot released
already is left as it is.
"""

from src.modules.fulfillment.application.dto.production_commitment_dto import ReleaseLotsCommand
from src.modules.fulfillment.application.dto.production_commitment_dto import ReleaseLotsResult
from src.modules.fulfillment.application.services.lot_release import release_by_planner
from src.modules.fulfillment.domain.errors import LotNotFoundError
from src.modules.fulfillment.domain.services.production_order_rules import ProductionOrderRules
from src.modules.fulfillment.ports.outbound.repositories.production_lot_repository import (
    IProductionLotRepository,
)
from src.modules.platform.application.services.schedule_recompute_port import ScheduleRecompute
from src.modules.platform.application.services.schedule_recompute_port import (
    recompute_schedule_after_commit,
)
from src.modules.platform.domain.entities.user import User
from src.modules.platform.infrastructure.logging.logger import log
from src.modules.platform.ports.outbound.unit_of_work_port import IUnitOfWork
from src.shared_kernel.domain.services.clock import now_utc


class ReleaseLots:
    def __init__(
        self,
        lot_repo: IProductionLotRepository,
        recompute_schedule: ScheduleRecompute | None = None,
        *,
        uow: IUnitOfWork,
    ) -> None:
        self._lots = lot_repo
        self._recompute = recompute_schedule
        self._uow = uow

    async def execute(self, actor: User, cmd: ReleaseLotsCommand) -> ReleaseLotsResult:
        ProductionOrderRules.assert_can_commit(actor)
        wanted = sorted(set(cmd.lot_ids))
        lots = await self._lots.get_by_ids(wanted)
        missing = sorted(set(wanted) - {lot.id for lot in lots})
        if missing:
            raise LotNotFoundError(f"Lot #{missing[0]} not found.")
        released = await release_by_planner(lots, self._lots, actor, now_utc())
        await self._uow.commit()
        log.info(f"Released {released} lot(s) by {actor.username}.")
        await recompute_schedule_after_commit(
            self._recompute, after="releasing lots; the release itself is committed."
        )
        return ReleaseLotsResult(released=released)
