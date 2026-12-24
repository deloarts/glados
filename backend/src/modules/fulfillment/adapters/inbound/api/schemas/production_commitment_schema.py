"""
Request and response schemas of the commitment: the overview the "extend
commitment" dialog reads and the extension itself.
"""

from datetime import date
from datetime import datetime

from pydantic import BaseModel
from pydantic import ConfigDict
from pydantic import Field

from src.modules.fulfillment.domain.value_objects.promise_status import MaterialReadinessKind
from src.modules.platform.adapters.inbound.api.schemas.base import ResponseModel


class ResourceCommitmentResponse(ResponseModel):
    """One machine, pool or the manual work, when both ids are empty."""

    machine_id: int | None
    machine_pool_id: int | None
    name: str
    committed_through: date | None
    last_commit: date | None
    stale: bool
    new_orders: int

    model_config = ConfigDict(from_attributes=True)


class CommitmentShiftResponse(ResponseModel):
    """A committed order whose forecast day is not its committed day."""

    order_id: int
    production_order_number: str
    lot_number: str
    committed_day: date
    forecast_day: date

    model_config = ConfigDict(from_attributes=True)


class CommitmentOverviewResponse(ResponseModel):
    """Where the commitment stands and what extending it would commit."""

    horizon_working_days: int
    committed_through: date
    dispatch_tolerance: int
    # After how many working days without a commit a resource is stale.
    stale_after_working_days: int
    resources: list[ResourceCommitmentResponse] = Field(default_factory=list)
    shifted: list[CommitmentShiftResponse] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


class ExtendCommitmentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Also sets every committed order's day to its forecast day, without
    # moving anything.
    redate: bool = False


class ExtendCommitmentResponse(ResponseModel):
    committed: int
    redated: int
    promises: int
    committed_through: date

    model_config = ConfigDict(from_attributes=True)


class ReleaseCandidateResponse(ResponseModel):
    """An open lot not released yet. `material` is ready, dated or assumed,
    and `ready` says whether the lot may go to the floor now."""

    lot_id: int
    lot_number: str
    project_number: str
    made_item_part_number: str
    made_item_article_name: str
    material: MaterialReadinessKind
    material_day: date | None
    forecast_start: datetime | None
    ready: bool

    model_config = ConfigDict(from_attributes=True)


class ReleaseLotsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lot_ids: list[int] = Field(min_length=1, max_length=500)


class ReleaseLotsResponse(ResponseModel):
    released: int

    model_config = ConfigDict(from_attributes=True)
