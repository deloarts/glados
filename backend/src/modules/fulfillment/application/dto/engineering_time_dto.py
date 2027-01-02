"""
DTOs of the engineering time entries. Amounts are net cents.
"""

from datetime import date
from datetime import datetime

from pydantic import BaseModel

from src.modules.fulfillment.domain.value_objects.engineering_time_source import (
    EngineeringTimeSource,
)
from src.modules.platform.application.dto.base import ResultBase


class UpdateEngineeringTimeCommand(BaseModel):
    person_id: int
    worked_on: date
    minutes: int
    note: str | None = None


class CreateEngineeringTimeCommand(UpdateEngineeringTimeCommand):
    made_item_id: int


class EngineeringTimeResult(ResultBase):
    created: datetime
    changed: datetime | None
    made_item_id: int
    person_id: int
    person_full_name: str
    worked_on: date
    minutes: int
    source: EngineeringTimeSource
    note: str | None
    # Empty while no engineering rate covers the day, and for a reader
    # without read:costs, which costs_hidden tells apart.
    hourly: int | None
    amount: int | None
    costs_hidden: bool
    creator_id: int
    creator_full_name: str
    changed_by_id: int | None
    changed_by_full_name: str | None
    changes: list[str]
