"""
A provision counts as pieces processed at its position, so on a MIXED
position it can leave the position's own production orders without input.
Recording one therefore requests the schedule walk, which stores whether
those orders are ready to start; a refused provision requests nothing.
"""

from datetime import date

import pytest

from src.modules.fulfillment.application.dto.production_lot_dto import (
    RecordLotPositionProvisionCommand,
)
from src.modules.fulfillment.application.use_cases.production_lot.record_lot_position_provision import (
    RecordLotPositionProvision,
)
from src.modules.fulfillment.domain.errors import LotPositionProvisionOverflowError
from src.modules.fulfillment.domain.value_objects.lot_status import LotPositionKind
from tests.unit.production_lot._floor import Floor
from tests.unit.production_lot.fakes import FakeRecomputeMachineSchedule
from tests.unit.production_lot.fakes import FakeUnitOfWork


async def _provisions(
    floor: Floor, recompute: FakeRecomputeMachineSchedule
) -> tuple[RecordLotPositionProvision, int, int]:
    """The use case, the lot's id and its single position's id, made
    EXTERNAL so it takes a provision."""
    lot = await floor.lot(10.0)
    [position] = await floor.positions(lot.id)
    position.kind = LotPositionKind.EXTERNAL
    await floor.lots.save_position(position)
    use_case = RecordLotPositionProvision(
        floor.lots, uow=FakeUnitOfWork(), recompute_schedule=recompute
    )
    return use_case, lot.id, position.id


async def test_provision_requests_the_schedule_walk_after_it_is_recorded() -> None:
    floor = Floor(positions=1)
    recompute = FakeRecomputeMachineSchedule()
    use_case, lot_id, position_id = await _provisions(floor, recompute)

    await use_case.execute(
        floor.planner,
        lot_id,
        position_id,
        RecordLotPositionProvisionCommand(quantity=4.0, provision_date=date(2026, 1, 3)),
    )

    assert recompute.calls == 1


async def test_provision_refused_requests_no_schedule_walk() -> None:
    floor = Floor(positions=1)
    recompute = FakeRecomputeMachineSchedule()
    use_case, lot_id, position_id = await _provisions(floor, recompute)

    with pytest.raises(LotPositionProvisionOverflowError):
        await use_case.execute(
            floor.planner,
            lot_id,
            position_id,
            RecordLotPositionProvisionCommand(quantity=11.0, provision_date=date(2026, 1, 3)),
        )

    assert recompute.calls == 0
