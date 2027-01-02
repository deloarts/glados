"""
HTTP schemas of the hourly cost rates. Amounts are net cents per hour.
"""

from datetime import date
from datetime import datetime

from pydantic import BaseModel
from pydantic import Field

from src.modules.fulfillment.domain.value_objects.cost_rate_kind import CostRateKind
from src.modules.platform.adapters.inbound.api.schemas.base import EntityResponse
from src.modules.platform.adapters.inbound.api.schemas.base import ResponseModel

# 100,000.00 per hour, well inside the integer column.
MAX_HOURLY_CENTS = 10_000_000


class CostRateUpdateRequest(BaseModel):
    valid_from: date
    amount: int = Field(..., gt=0, le=MAX_HOURLY_CENTS)
    note: str | None = None


class CostRateCreateRequest(CostRateUpdateRequest):
    kind: CostRateKind
    # Required for a machine rate, refused for a labour rate.
    machine_id: int | None = Field(default=None, gt=0)


class CostRateResponse(EntityResponse):
    created: datetime
    changed: datetime | None
    kind: CostRateKind
    machine_id: int | None
    valid_from: date
    amount: int
    note: str | None
    creator_id: int
    creator_full_name: str
    changed_by_id: int | None
    changed_by_full_name: str | None
    changes: list[str]
    # True once the cost of finished work was computed with the rate, which
    # fixes its amount and start and keeps it from being deleted.
    in_use: bool


class MachineHourlyCostResponse(ResponseModel):
    machine_id: int
    without_staff: int
    # Empty while no production labour rate is in force.
    with_staff: int | None
    valid_from: date


class CurrentCostRatesResponse(ResponseModel):
    day: date
    production_labour: int | None
    engineering_labour: int | None
    machines: list[MachineHourlyCostResponse]
