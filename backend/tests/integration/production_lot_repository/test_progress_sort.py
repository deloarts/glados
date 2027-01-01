"""The lots list sorted by how much of each lot is made, which the dashboard
asks for to show the least complete lots in work."""

from sqlalchemy import insert

from src.modules.fulfillment.adapters.outbound.persistence.models.lot_position_model import (
    LotPositionOrmModel,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories.production_lot_repository import (
    SqlAlchemyProductionLotRepository,
)
from src.modules.fulfillment.domain.value_objects.lot_status import LotStatus
from src.modules.fulfillment.ports.outbound.repositories.production_lot_repository import (
    LotFilterDto,
)
from tests.integration.production_lot_repository.test_column_filters import _make_bare_lot
from tests.integration.repository_reads._graph import NOW


async def test_lots_sort_by_the_share_their_last_position_completed(
    db, create_user, allow_lifecycle_drift
) -> None:
    user = await create_user()

    async def lot(number: str, *completed: float) -> int:
        lot_id = await _make_bare_lot(db, user.id, number, LotStatus.IN_PROGRESS, None)
        for sequence, quantity in enumerate(completed, start=1):
            await db.execute(
                insert(LotPositionOrmModel).values(
                    created=NOW,
                    lot_id=lot_id,
                    sequence=sequence,
                    kind="internal",
                    status="in_progress",
                    quantity=10.0,
                    quantity_completed=quantity,
                    creator_id=user.id,
                )
            )
        return lot_id

    # Of two lots at zero the older one comes first, it waits longer.
    # Only the last position counts: the first one is done, the lot is not.
    half = await lot("LN-HALF", 5.0)
    barely = await lot("LN-BARELY", 10.0, 1.0)
    nothing = await lot("LN-NOTHING")
    newer = await lot("LN-NEWER")
    await db.commit()

    async def page(direction: str) -> list[int]:
        _, lots = await SqlAlchemyProductionLotRepository(db).get_multi(
            LotFilterDto(order_by="progress", order_dir=direction, limit=10)
        )
        return [found.id for found in lots]

    assert await page("asc") == [nothing, newer, barely, half]
    assert await page("desc") == [half, barely, newer, nothing]
