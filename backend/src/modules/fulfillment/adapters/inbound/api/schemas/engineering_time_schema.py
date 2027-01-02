"""
HTTP request schemas of the engineering time entries.
"""

from datetime import date

from pydantic import BaseModel
from pydantic import Field

MINUTES_PER_DAY = 24 * 60


class EngineeringTimeUpdateRequest(BaseModel):
    person_id: int = Field(..., gt=0)
    worked_on: date
    minutes: int = Field(..., gt=0, le=MINUTES_PER_DAY)
    note: str | None = None


class EngineeringTimeCreateRequest(EngineeringTimeUpdateRequest):
    made_item_id: int = Field(..., gt=0)
