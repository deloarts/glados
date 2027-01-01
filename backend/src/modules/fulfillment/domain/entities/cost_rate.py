"""
An hourly cost rate from a day on. It holds until the next rate of the same
machine, or of the same kind of labour, starts, so a change of costs is a
new row and the earlier rates stay known.
"""

from dataclasses import dataclass
from dataclasses import field
from datetime import date
from datetime import datetime

from src.modules.fulfillment.domain.value_objects.cost_rate_kind import CostRateKind
from src.shared_kernel.domain.entities.base import Entity


@dataclass
class CostRate(Entity):
    created: datetime
    changed: datetime | None
    kind: CostRateKind
    machine_id: int | None  # set for a machine rate only
    valid_from: date  # a day in the tenant's timezone
    amount: int  # net cents per hour
    note: str | None
    creator_id: int
    changes: list[str] = field(default_factory=list)

    # Denormalized (read-only, populated by the repository mapper)
    creator_full_name: str = ""
    changed_by_id: int | None = None
    changed_by_full_name: str | None = None
