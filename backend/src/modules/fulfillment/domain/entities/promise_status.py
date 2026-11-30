"""The stored promise of a lot and of a project: the buffer status with the
reason and what decided it, the forecast finish it was measured from, and
the hysteresis state. A new colour counts only after it has held for the
hysteresis time, so the row keeps the colour, since when it holds and the
colour that is pending. That makes the row state, not a cache that could be
rebuilt.

A lot's row is frozen when the lot completes and is kept, so a later view
can compare the promise with what happened. A project's row is frozen
while the project has no open lot.
"""

from dataclasses import dataclass
from datetime import date
from datetime import datetime

from src.modules.fulfillment.domain.value_objects.promise_status import PromiseReason
from src.modules.fulfillment.domain.value_objects.promise_status import PromiseStatus
from src.shared_kernel.domain.entities.base import Entity


@dataclass
class LotPromiseStatus(Entity):
    lot_id: int  # → ProductionLot
    status: PromiseStatus
    reason: PromiseReason
    # The position whose constraint set the forecast finish.
    deciding_position_id: int | None
    # Whether the forecast rests on an estimate of the promise rather than
    # the scheduler's dates, and whether on an assumed material date.
    estimated: bool
    assumed: bool
    forecast_finish: datetime | None
    target_date: date | None
    status_since: datetime
    pending_status: PromiseStatus | None
    pending_since: datetime | None
    # The walk the status was computed from, so an older result never
    # overwrites a newer one.
    walk_at: datetime
    computed_at: datetime
    frozen_at: datetime | None = None


@dataclass
class ProjectPromiseStatus(Entity):
    """The "all made parts ready" promise of a project: the latest forecast
    finish over its open lots against the project's made-parts date."""

    project_id: int  # → Project
    status: PromiseStatus
    reason: PromiseReason
    # The lot whose forecast finish is the project's.
    deciding_lot_id: int | None
    estimated: bool
    assumed: bool
    forecast_finish: datetime | None
    target_date: date | None
    lot_count: int
    green_lot_count: int
    status_since: datetime
    pending_status: PromiseStatus | None
    pending_since: datetime | None
    walk_at: datetime
    computed_at: datetime
    frozen_at: datetime | None = None
