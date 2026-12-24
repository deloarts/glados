"""The release of a lot to the floor.

A released lot's orders are planned in their place in the queue and
committed with the next extension of the commitment; an unreleased lot's
orders stay provisional and are planned behind the released orders of their
machine, so a lot that waits for its material does not hold up the work
behind it. Release is a stamp on the lot and one way. The release mode
decides who sets it: off releases every lot, automatic a lot once it is
ready (ready_for_release), and manual only a planner. A lot whose work has
started counts as released in every mode. Starting work is never blocked by
release.
"""

from datetime import date

from src.modules.fulfillment.domain.entities.production_lot import ProductionLot
from src.modules.fulfillment.domain.services.promise import MaterialReadiness
from src.modules.fulfillment.domain.value_objects.lot_status import TERMINAL_LOT_STATUSES
from src.modules.fulfillment.domain.value_objects.lot_status import LotPositionStatus
from src.modules.fulfillment.domain.value_objects.lot_status import LotStatus
from src.modules.fulfillment.domain.value_objects.promise_status import MaterialReadinessKind
from src.modules.fulfillment.domain.value_objects.release_mode import ReleaseMode

_STARTED_POSITION_STATUSES = frozenset(
    {
        LotPositionStatus.IN_PROGRESS,
        LotPositionStatus.PARTIALLY_COMPLETED,
        LotPositionStatus.COMPLETED,
    }
)


def work_started(lot: ProductionLot) -> bool:
    return lot.status == LotStatus.IN_PROGRESS or any(
        position.status in _STARTED_POSITION_STATUSES for position in lot.positions
    )


def can_be_released(lot: ProductionLot) -> bool:
    return lot.released_at is None and lot.status not in TERMINAL_LOT_STATUSES


def releases_by_itself(lot: ProductionLot, mode: ReleaseMode, *, ready: bool) -> bool:
    """Whether the release mode releases this lot without a planner: every
    lot when release is off, a lot whose work has started, and in automatic
    mode a lot that is ready for release."""
    if not can_be_released(lot):
        return False
    if mode is ReleaseMode.OFF or work_started(lot):
        return True
    return mode is ReleaseMode.AUTOMATIC and ready


def ready_for_release(material: MaterialReadiness, horizon_end: date) -> bool:
    """A lot is ready once the material of its first step is in the house,
    or dated on or before the last day of the committed horizon. The horizon
    and not the lot's forecast start is the yardstick, since the engine
    never starts a first step before its material day, so every dated lot
    would pass against its own forecast. An assumed date is no date, so
    such a lot waits for a planner. Release is one way and the horizon only
    moves forward, so a released lot holds its place in the queue for at
    most one horizon."""
    if material.kind is MaterialReadinessKind.READY:
        return True
    return (
        material.kind is MaterialReadinessKind.DATED
        and material.day is not None
        and material.day <= horizon_end
    )
