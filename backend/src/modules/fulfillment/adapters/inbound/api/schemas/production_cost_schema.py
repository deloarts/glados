"""HTTP schema of the filters of the machine cost report."""

from datetime import date

from fastapi import Query
from pydantic import BaseModel
from pydantic import model_validator

from src.modules.fulfillment.ports.outbound.repositories.production_order_cost_repository import (
    CostScope,
)
from src.modules.platform.domain.exceptions import InvalidInputError

# Two calendar years, a leap day included, as on the KPI page that shows it.
MAX_PERIOD_DAYS = 731


class MachineCostFilterParams(BaseModel):
    date_from: date = Query(...)
    date_to: date = Query(...)
    machine_id: int | None = Query(default=None)
    machine_pool_id: int | None = Query(default=None)
    project_id: int | None = Query(default=None)
    customer_id: int | None = Query(default=None)

    # A domain error, not a ValueError: these params are a Depends() model,
    # whose ValueError FastAPI would answer with a 500 instead of a 422.
    @model_validator(mode="after")
    def validate_filter(self) -> "MachineCostFilterParams":
        if self.date_to < self.date_from:
            raise InvalidInputError("date_to must not be before date_from.")
        if (self.date_to - self.date_from).days >= MAX_PERIOD_DAYS:
            raise InvalidInputError("The period is longer than two years. Choose a shorter period.")
        if self.machine_id is not None and self.machine_pool_id is not None:
            raise InvalidInputError("machine_id and machine_pool_id are mutually exclusive.")
        return self

    def to_scope(self) -> CostScope:
        return CostScope(**self.model_dump())
