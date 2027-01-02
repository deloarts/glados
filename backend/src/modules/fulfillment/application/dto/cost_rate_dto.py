"""
DTOs of the hourly cost rates. Amounts are net cents per hour.
"""

from datetime import date
from datetime import datetime

from pydantic import BaseModel

from src.modules.fulfillment.domain.value_objects.cost_rate_kind import CostRateKind
from src.modules.platform.application.dto.base import ResultBase
from src.modules.platform.application.dto.base import ResultModel


class UpdateCostRateCommand(BaseModel):
    valid_from: date
    amount: int
    note: str | None = None


class CreateCostRateCommand(UpdateCostRateCommand):
    kind: CostRateKind
    machine_id: int | None = None


class CostRateResult(ResultBase):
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
    # True once the cost of finished work was computed with the rate.
    in_use: bool


class MachineHourlyCostResult(ResultModel):
    machine_id: int
    without_staff: int
    with_staff: int | None
    valid_from: date


class CurrentCostRatesResult(ResultModel):
    day: date
    production_labour: int | None
    engineering_labour: int | None
    machines: list[MachineHourlyCostResult]
