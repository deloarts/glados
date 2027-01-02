"""
Time one person spent on one day designing a made item, in the revision the
entry names. Its cost is frozen with the engineering rate of that day, and
stays empty until such a rate exists.
"""

from dataclasses import dataclass
from dataclasses import field
from datetime import date
from datetime import datetime

from src.modules.fulfillment.domain.value_objects.engineering_time_source import (
    EngineeringTimeSource,
)
from src.shared_kernel.domain.entities.base import Entity


@dataclass
class EngineeringTime(Entity):
    created: datetime
    changed: datetime | None
    made_item_id: int
    person_id: int
    worked_on: date  # a day in the tenant's timezone
    minutes: int
    source: EngineeringTimeSource
    note: str | None
    creator_id: int
    # All three are set together.
    rate_id: int | None = None
    hourly: int | None = None  # net cents per hour, as applied
    amount: int | None = None  # net cents
    changes: list[str] = field(default_factory=list)

    # Denormalized (read-only, populated by the repository mapper)
    person_full_name: str = ""
    creator_full_name: str = ""
    changed_by_id: int | None = None
    changed_by_full_name: str | None = None
