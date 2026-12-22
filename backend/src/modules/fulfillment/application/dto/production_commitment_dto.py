"""
Commands and results of the commitment: where each resource's commitment
stands, extending it, and what an extension commits.
"""

from datetime import date

from pydantic import BaseModel
from pydantic import Field


class ResourceCommitmentResult(BaseModel):
    """One machine, pool or the manual work (both ids None): the latest
    committed day of its open orders, the day of its newest commit, whether
    that commit is stale, and how many orders an extension would commit."""

    machine_id: int | None
    machine_pool_id: int | None
    name: str
    committed_through: date | None
    last_commit: date | None
    stale: bool
    new_orders: int


class CommitmentShiftResult(BaseModel):
    """A committed order whose forecast day is not its committed day."""

    order_id: int
    production_order_number: str
    lot_number: str
    committed_day: date
    forecast_day: date


class CommitmentOverviewResult(BaseModel):
    """What extending the commitment would do now: the last day inside the
    horizon, each resource, and the committed orders whose day "re-date,
    keep the sequence" would refresh."""

    horizon_working_days: int
    committed_through: date
    # How many of a machine's first dispatch list entries the floor may
    # start in sequence; the floor's views read it here, since the planning
    # settings need read:settings.
    dispatch_tolerance: int
    # After how many working days without a commit a resource is stale,
    # which the board explains with Show Stale.
    stale_after_working_days: int
    resources: list[ResourceCommitmentResult] = Field(default_factory=list)
    shifted: list[CommitmentShiftResult] = Field(default_factory=list)


class ExtendCommitmentCommand(BaseModel):
    # Also sets every committed order's day to its forecast day.
    redate: bool = False


class ExtendCommitmentResult(BaseModel):
    """What an extension committed: new orders, refreshed days, promises."""

    committed: int
    redated: int
    promises: int
    committed_through: date
