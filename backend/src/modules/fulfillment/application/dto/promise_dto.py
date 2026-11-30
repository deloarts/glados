"""
Results of the lot and project promises for the read paths.
"""

from datetime import date
from datetime import datetime

from pydantic import BaseModel

from src.modules.fulfillment.domain.entities.promise_status import LotPromiseStatus
from src.modules.fulfillment.domain.entities.promise_status import ProjectPromiseStatus
from src.modules.fulfillment.domain.value_objects.promise_status import PromiseReason
from src.modules.fulfillment.domain.value_objects.promise_status import PromiseStatus


class LotPromiseResult(BaseModel):
    status: PromiseStatus
    reason: PromiseReason
    deciding_position_id: int | None
    estimated: bool
    assumed: bool
    forecast_finish: datetime | None
    target_date: date | None
    status_since: datetime
    # The colour waiting for the hysteresis time to pass.
    pending_status: PromiseStatus | None
    # The lot completed and its promise is kept as it last stood.
    frozen: bool

    @classmethod
    def of(cls, row: LotPromiseStatus) -> "LotPromiseResult":
        return cls(
            status=row.status,
            reason=row.reason,
            deciding_position_id=row.deciding_position_id,
            estimated=row.estimated,
            assumed=row.assumed,
            forecast_finish=row.forecast_finish,
            target_date=row.target_date,
            status_since=row.status_since,
            pending_status=row.pending_status,
            frozen=row.frozen_at is not None,
        )


class ProjectPromiseResult(BaseModel):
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
    # The project has no open lot, so its promise is kept as it last stood.
    frozen: bool

    @classmethod
    def of(
        cls, row: ProjectPromiseStatus, deciding_lot_number: str | None
    ) -> "ProjectPromiseResult":
        return cls(
            project_id=row.project_id,
            status=row.status,
            reason=row.reason,
            deciding_lot_id=row.deciding_lot_id,
            deciding_lot_number=deciding_lot_number,
            estimated=row.estimated,
            assumed=row.assumed,
            forecast_finish=row.forecast_finish,
            target_date=row.target_date,
            lot_count=row.lot_count,
            green_lot_count=row.green_lot_count,
            status_since=row.status_since,
            pending_status=row.pending_status,
            frozen=row.frozen_at is not None,
        )
