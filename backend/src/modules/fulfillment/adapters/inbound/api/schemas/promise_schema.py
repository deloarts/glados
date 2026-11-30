"""
HTTP response schemas of the lot and project promises. Web only: the lot
and project reads of the `pat` API do not carry them.
"""

from datetime import date
from datetime import datetime

from pydantic import BaseModel

from src.modules.fulfillment.domain.value_objects.promise_status import PromiseReason
from src.modules.fulfillment.domain.value_objects.promise_status import PromiseStatus


class LotPromiseResponse(BaseModel):
    """The buffer status of a lot's promise, the reason and the position
    that set its forecast finish, and the hysteresis state."""

    status: PromiseStatus
    reason: PromiseReason
    deciding_position_id: int | None
    estimated: bool
    assumed: bool
    forecast_finish: datetime | None
    target_date: date | None
    status_since: datetime
    pending_status: PromiseStatus | None
    frozen: bool


class ProjectPromiseResponse(BaseModel):
    """The "all made parts ready" promise of a project, from its open lots."""

    project_id: int
    status: PromiseStatus
    reason: PromiseReason
    deciding_lot_id: int | None
    deciding_lot_number: str | None
    estimated: bool
    assumed: bool
    forecast_finish: datetime | None
    target_date: date | None
    lot_count: int
    green_lot_count: int
    status_since: datetime
    pending_status: PromiseStatus | None
    frozen: bool
